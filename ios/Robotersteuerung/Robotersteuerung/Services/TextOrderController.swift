import Combine
import Foundation

/// Was ein Auftrag in Worten vom Reiter „Karte“ braucht: die Lage lesen und
/// die zwei vorhandenen Wege „Hinfahren“ und „Fahrt abbrechen“ benutzen.
/// Sonst nichts. In der App ist das der `RobotMapController`.
@MainActor
protocol TextOrderRobot: AnyObject {
    var textOrderSituation: TextOrderSituation { get }
    /// Warum „Hinfahren“ zu diesem Raum gerade gesperrt ist, oder `nil`.
    func textOrderBlockingReason(roomID: String) -> String?
    /// Ruft `driveToRoom(id:)` auf. `nil`: gesendet; sonst, warum nicht.
    func sendTextOrderDrive(roomID: String) -> String?
    /// Ruft `cancelRoomDrive()` auf, wenn eine Fahrt läuft und nicht schon ein
    /// Abbruch unterwegs ist.
    func cancelTextOrderDrive()
    /// Meldet jede Änderung der Lage, nachdem sie vollständig ist.
    func onTextOrderChange(_ handler: @escaping @MainActor () -> Void) -> AnyCancellable
}

/// Prüfnaht für Tests. Die Vorgaben sind das Verhalten der App.
struct TextOrderControllerSeam {
    var client = TextOrderClient()
    var settings = TextOrderSettingsStore.live
    var now: @MainActor @Sendable () -> Date = { Date() }
    var makeOrderID: @MainActor @Sendable () -> String = { UUID().uuidString }
}

/// Führt einen Auftrag in Worten durch: fragt den Auftragsdienst, zeigt den
/// Vorschlag und ruft nach „Fahren“ den vorhandenen Weg von „Hinfahren“ auf.
/// Alle Regeln stehen in `TextOrderFlow`; hier passiert genau das, was der
/// Ablauf als `Effect` verlangt, und das genau einmal.
@MainActor
final class TextOrderController: ObservableObject {
    /// Abstand der Frage „Ist die KI bereit?“, solange die Karte zu sehen ist.
    private static let serviceCheckInterval: UInt64 = 30_000_000_000

    @Published private(set) var flow = TextOrderFlow()
    @Published private(set) var serviceState: TextOrderServiceState = .notConfigured
    @Published private(set) var endpoint: TextOrderEndpoint?
    /// Der Vorschlag steht lange genug da; erst jetzt ist „Fahren“ bedienbar.
    @Published private(set) var proposalIsReadable = false
    /// Ändert sich, wenn die Auskunft über den Dienst neu geholt werden soll
    /// (Reiter oder App wieder vorn, neue Einstellung).
    @Published private(set) var serviceWatchID = 0

    private let seam: TextOrderControllerSeam
    private weak var robot: (any TextOrderRobot)?
    private var robotChanges: AnyCancellable?
    private var askTask: Task<Void, Never>?
    private var wakeUpTask: Task<Void, Never>?

    init(seam: TextOrderControllerSeam = TextOrderControllerSeam()) {
        self.seam = seam
    }

    // MARK: Reiter

    /// Der Reiter „Karte“ erscheint, oder die App ist wieder vorn. Das kommt
    /// auch ohne vorheriges `stop()` vor (Kontrollzentrum auf und zu); dann
    /// ändert sich nichts.
    func start(robot: any TextOrderRobot) {
        let isNew = self.robot !== robot || robotChanges == nil
        if isNew {
            self.robot = robot
            robotChanges = robot.onTextOrderChange { [weak self] in
                self?.robotChanged()
            }
        }
        let stored = seam.settings.load()
        guard isNew || stored != endpoint else { return }
        use(stored)
    }

    /// Reiter verlassen oder App im Hintergrund: Ein laufender Auftrag endet.
    func stop(_ leaving: TextOrderFlow.Leaving) {
        let now = seam.now()
        apply { flow in
            flow.leave(leaving, now: now)
            return nil
        }
        robotChanges = nil
        robot = nil
    }

    // MARK: Tippen

    /// „KI fragen“
    func submit(_ text: String) {
        guard let robot, endpoint != nil else { return }
        let situation = robot.textOrderSituation
        let orderID = seam.makeOrderID()
        let now = seam.now()
        apply { $0.start(text: text, orderID: orderID, situation: situation, now: now) }
    }

    /// „Fahren“
    func confirm() {
        guard let robot, case let .proposal(proposal) = flow.phase else { return }
        let situation = robot.textOrderSituation
        let blockingReason = robot.textOrderBlockingReason(roomID: proposal.roomID)
        let now = seam.now()
        apply {
            $0.confirm(situation: situation, roomBlockingReason: blockingReason, now: now)
        }
    }

    /// „Nein“
    func decline() {
        let now = seam.now()
        apply { flow in
            flow.decline(now: now)
            return nil
        }
    }

    /// „Antworten“
    func answer(_ text: String) {
        guard let robot else { return }
        let situation = robot.textOrderSituation
        let now = seam.now()
        apply { $0.answer(text, situation: situation, now: now) }
    }

    /// „Auftrag beenden“
    func endOrder() {
        let now = seam.now()
        apply { $0.endByUser(now: now) }
    }

    // MARK: Ablauf

    private func robotChanged() {
        guard flow.isActive, let robot else { return }
        let situation = robot.textOrderSituation
        let now = seam.now()
        apply { $0.observe(situation, now: now) }
    }

    /// Wendet ein Ereignis an und führt seine Handlung genau einmal aus.
    private func apply(_ event: (inout TextOrderFlow) -> TextOrderFlow.Effect?) {
        var next = flow
        let effect = event(&next)
        if next != flow {
            flow = next
        }
        if !flow.isAsking {
            // Die Antwort interessiert nicht mehr; die Verbindung wird beendet.
            askTask?.cancel()
            askTask = nil
        }
        updateReadability()
        scheduleWakeUp()
        switch effect {
        case .none:
            break
        case let .ask(request):
            ask(request)
        case let .drive(roomID):
            let refusal = robot.map { $0.sendTextOrderDrive(roomID: roomID) }
                ?? "Nicht gesendet: Keine Verbindung zu Amadeus."
            if let refusal {
                apply { flow in
                    flow.driveWasNotSent(reason: refusal)
                    return nil
                }
            }
        case .cancelDrive:
            robot?.cancelTextOrderDrive()
        }
    }

    private func ask(_ request: TextOrderRequest) {
        askTask?.cancel()
        guard let endpoint else {
            received(.failure(.notConfigured), for: request)
            return
        }
        let client = seam.client
        askTask = Task { [weak self] in
            let answer = await client.decide(request, at: endpoint)
            guard !Task.isCancelled else { return }
            self?.received(answer, for: request)
        }
    }

    private func received(
        _ answer: Result<TextOrderDecision, TextOrderServiceProblem>,
        for request: TextOrderRequest
    ) {
        switch answer {
        case .success:
            if case .ready = serviceState {} else {
                serviceState = .ready(modelName: "")
            }
        case let .failure(problem):
            serviceState = .problem(problem)
        }
        guard let robot else { return }
        let situation = robot.textOrderSituation
        let now = seam.now()
        apply { flow in
            flow.receive(answer, for: request, situation: situation, now: now)
            return nil
        }
    }

    private func updateReadability() {
        var readable = false
        if case let .proposal(proposal) = flow.phase {
            readable = TextOrderPolicy.isReadable(shownAt: proposal.shownAt, now: seam.now())
        }
        if readable != proposalIsReadable {
            proposalIsReadable = readable
        }
    }

    /// Meldet sich zur nächsten Zeitgrenze des Ablaufs: „Fahren“ wird frei,
    /// oder ein unbeantworteter Vorschlag verfällt. Dafür braucht es sonst
    /// kein Ereignis von Amadeus.
    private func scheduleWakeUp() {
        wakeUpTask?.cancel()
        wakeUpTask = nil
        guard let expiresAt = flow.expiresAt else { return }
        var delay = expiresAt.timeIntervalSince(seam.now())
        if case .proposal = flow.phase, !proposalIsReadable {
            delay = min(delay, TextOrderPolicy.minimumReadingTime)
        }
        let nanoseconds = UInt64((max(0, delay) + 0.05) * 1_000_000_000)
        wakeUpTask = Task { [weak self] in
            do {
                try await Task.sleep(nanoseconds: nanoseconds)
            } catch {
                return
            }
            guard let self, let robot = self.robot else { return }
            let situation = robot.textOrderSituation
            let now = self.seam.now()
            self.apply { $0.observe(situation, now: now) }
        }
    }

    // MARK: Auftragsdienst

    private func use(_ new: TextOrderEndpoint?) {
        endpoint = new
        serviceState = new == nil ? .notConfigured : .unknown
        serviceWatchID += 1
    }

    /// Läuft, solange die Karte „Auftrag in Worten“ zu sehen ist: fragt alle
    /// 30 s, ob die KI bereit ist. Während eines Auftrags nicht; dann zeigt
    /// jede Frage selbst, ob der Dienst antwortet.
    func watchService() async {
        while !Task.isCancelled {
            if !flow.isActive {
                await checkService()
            }
            do {
                try await Task.sleep(nanoseconds: Self.serviceCheckInterval)
            } catch {
                return
            }
        }
    }

    /// Eine Frage nach dem Zustand des Dienstes.
    func checkService() async {
        guard let asked = endpoint else {
            serviceState = .notConfigured
            return
        }
        switch serviceState {
        case .notConfigured, .unknown:
            serviceState = .checking
        case .checking, .ready, .problem:
            // Bis zur Antwort bleibt die letzte Auskunft stehen.
            break
        }
        let answer = await seam.client.status(of: asked)
        guard !Task.isCancelled, asked == endpoint else { return }
        switch answer {
        case let .success(status) where status.isReady:
            serviceState = .ready(modelName: status.modelName)
        case let .success(status):
            serviceState = .problem(.modelNotReady(status.modelName))
        case let .failure(problem):
            serviceState = .problem(problem)
        }
    }

    /// Speichert Adresse und Kopplungscode. `nil`: gespeichert; sonst der
    /// Grund für die Anzeige, dann bleibt alles, wie es war.
    func saveService(address: String, pairingCode: String) -> String? {
        guard !flow.isActive else { return Self.busyReason }
        let normalizedAddress: String
        switch TextOrderServiceAddress.normalized(address) {
        case let .success(value):
            normalizedAddress = value
        case let .failure(problem):
            return problem.message
        }
        guard let code = TextOrderPairingCode.normalized(pairingCode) else {
            return TextOrderPairingCode.formatHint
        }
        let new = TextOrderEndpoint(address: normalizedAddress, pairingCode: code)
        if let problem = seam.settings.save(new) {
            return problem
        }
        use(new)
        return nil
    }

    /// Rückfall: Danach verhält sich die App wie vor diesem Ausbau.
    func removeService() -> String? {
        guard !flow.isActive else { return Self.busyReason }
        seam.settings.remove()
        use(nil)
        flow = TextOrderFlow()
        return nil
    }

    private static let busyReason = "Erst den laufenden Auftrag beenden."
}
