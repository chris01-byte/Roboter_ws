import Combine
import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import Testing
@testable import Robotersteuerung

// `TextOrderController` und `TextOrderClient` mit gespieltem Auftragsdienst
// und gespieltem Reiter „Karte“: Was wird wann und wie oft gesendet? Den
// Ablauf mit dem echten Karten-Controller prüft `TextOrderMapFlowTests`.

@Suite(.serialized)
@MainActor
struct TextOrderControllerTests {
    // MARK: Ein ganzer Auftrag

    @Test
    func aWholeOrderAsksAndDrivesExactlyOncePerStep() async throws {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        #expect(c.endpoint == service.endpoint)
        service.decide = { _ in ["art": "fahre", "raum_id": "bad", "text": "genannt"] }

        c.submit("Fahr ins Bad, danach fertig")
        #expect(c.flow.isAsking)
        #expect(await eventually { c.flow.currentRoomID == "bad" })
        #expect(service.log == ["GET /v1/zustand", "POST /v1/entscheidung"])
        #expect(service.codes == ["ABCD-EFGH-JKMN", "ABCD-EFGH-JKMN"])
        #expect(service.contentTypes == ["", "application/json; charset=utf-8"])
        #expect(service.lastBody["auftrag"] as? String == "Fahr ins Bad, danach fertig")
        #expect(service.lastBody["auftrag_id"] as? String == "auftrag-1")
        #expect(robot.drives.isEmpty)

        // In der ersten Sekunde ist „Fahren“ gesperrt, danach von selbst frei.
        #expect(!c.proposalIsReadable)
        c.confirm()
        #expect(robot.drives.isEmpty)
        #expect(await eventually { c.proposalIsReadable })
        c.confirm()
        c.confirm()
        c.confirm()
        #expect(robot.drives == ["bad"])
        #expect(!c.proposalIsReadable)

        // Angenommen, Fahrt, angekommen: genau eine neue Frage.
        service.decide = { _ in ["art": "fertig", "text": "Erledigt."] }
        robot.driveRuns("bad")
        guard case .driving = c.flow.phase else {
            Issue.record("Fahrt erwartet, war \(c.flow.phase)")
            return
        }
        robot.change {
            $0.mission = .idle
            $0.lastOutcome = robot.outcome("bad", .arrived)
        }
        robot.change { _ in }
        #expect(await eventually { c.flow.phase == .ended(.finished("Erledigt.")) })
        await settle()
        #expect(service.log == [
            "GET /v1/zustand", "POST /v1/entscheidung", "GET /v1/zustand", "POST /v1/entscheidung"
        ])
        let history = try #require(service.lastBody["verlauf"] as? [[String: Any]])
        #expect(history.count == 1 && history[0]["ergebnis"] as? String == "angekommen")
        #expect(robot.drives == ["bad"] && robot.cancels == 0)
        #expect(c.serviceState == .ready(modelName: ""))
    }

    @Test
    func aRefusedSendShowsItsReasonAndRepeatsNothing() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.decide = { _ in ["art": "fahre", "raum_id": "bad", "text": ""] }
        c.submit("Fahr ins Bad")
        #expect(await eventually { c.proposalIsReadable })

        // Die Sperre von „Hinfahren“ zu diesem Raum.
        robot.blockingReasons["bad"] = "Fahrziel ungültig – bitte neu setzen"
        c.confirm()
        guard case let .proposal(blocked) = c.flow.phase else {
            Issue.record("Vorschlag erwartet, war \(c.flow.phase)")
            return
        }
        #expect(blocked.problem == "Nicht gesendet: Fahrziel ungültig – bitte neu setzen")

        // Der Karten-Controller sendet doch nicht.
        robot.blockingReasons = [:]
        robot.driveRefusal = "Nicht gesendet: Keine Verbindung zu Amadeus."
        c.confirm()
        guard case let .proposal(refused) = c.flow.phase else {
            Issue.record("Vorschlag erwartet, war \(c.flow.phase)")
            return
        }
        #expect(refused.problem == "Nicht gesendet: Keine Verbindung zu Amadeus.")
        #expect(c.proposalIsReadable, "Er war schon zu lesen")
        robot.driveRefusal = nil
        robot.change { _ in }
        await settle()
        #expect(robot.drives.isEmpty)
        c.confirm()
        #expect(robot.drives == ["bad"])
        #expect(service.log.count == 2)
    }

    // MARK: Ende

    @Test
    func endingTheOrderAbandonsTheQuestion() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.holdsDecisions = true
        c.submit("Fahr ins Bad")
        #expect(await eventually { service.heldDecisions == 1 })
        c.endOrder()
        #expect(c.flow.phase == .ended(.byUser(stopsDrive: false)))
        #expect(await eventually { service.cancelledDecisions == 1 }, "Die Verbindung wird beendet")
        await settle()
        #expect(c.flow.phase == .ended(.byUser(stopsDrive: false)))
        #expect(robot.drives.isEmpty)
        // Ein aufgegebener Auftrag sagt nichts über den Dienst.
        if case .problem = c.serviceState {
            Issue.record("Kein Problem des Dienstes: \(c.serviceState)")
        }
    }

    @Test
    func endingTheOrderDuringADriveStopsAmadeus() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.decide = { _ in ["art": "fahre", "raum_id": "bad", "text": ""] }
        c.submit("Fahr ins Bad")
        #expect(await eventually { c.proposalIsReadable })
        c.confirm()
        // Solange die Bestätigung aussteht, ist „Auftrag beenden“ gesperrt.
        c.endOrder()
        #expect(c.flow.isActive && robot.cancels == 0)
        robot.driveRuns("bad")
        // „Fahrt abbrechen“ in der Leiste ging verloren: „Auftrag beenden“
        // hält noch einmal an, mehrfaches Tippen aber nur einmal.
        robot.change { $0.driveRequest = .canceling }
        robot.change { $0.driveRequest = .unconfirmed }
        c.endOrder()
        c.endOrder()
        #expect(robot.cancels == 1)
        #expect(c.flow.phase == .ended(.byUser(stopsDrive: true)))
        robot.change {
            $0.driveRequest = .none
            $0.mission = .idle
            $0.lastOutcome = robot.outcome("bad", .canceled)
        }
        await settle()
        #expect(c.flow.phase == .ended(.byUser(stopsDrive: true)))
        #expect(service.log.count == 2, "Nach dem Ende wird nichts gefragt")
    }

    @Test
    func leavingTheTabEndsTheOrderAndNothingStartsBehindIt() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.decide = { _ in ["art": "fahre", "raum_id": "bad", "text": ""] }
        c.submit("Fahr ins Bad")
        #expect(await eventually { c.proposalIsReadable })
        c.stop(.tab)
        #expect(c.flow.phase == .ended(.leftTab(whileDriving: false)))
        #expect(!robot.isObserved)
        c.confirm()
        c.answer("Bad")
        c.submit("Fahr in die Küche")
        await settle()
        #expect(robot.drives.isEmpty && service.log.count == 2)
        #expect(c.flow.phase == .ended(.leftTab(whileDriving: false)))
        // Zurück im Reiter: Das Ende steht noch da, ein neuer Auftrag geht.
        c.start(robot: robot)
        #expect(robot.isObserved)
        #expect(c.flow.phase == .ended(.leftTab(whileDriving: false)))
        c.submit("Fahr in die Küche")
        #expect(c.flow.isAsking)
        // App im Hintergrund: dasselbe, mit eigenem Grund.
        c.stop(.background)
        #expect(c.flow.phase == .ended(.inBackground(whileDriving: false)))
        // Ohne laufenden Auftrag ändert das Verlassen nichts.
        let ended = c.flow
        c.stop(.tab)
        #expect(c.flow == ended)
    }

    @Test
    func emergencyStopEndsTheOrderAtOnce() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.holdsDecisions = true
        c.submit("Fahr ins Bad")
        #expect(await eventually { service.heldDecisions == 1 })
        robot.change { $0.estopActive = true }
        #expect(c.flow.phase == .ended(.emergencyStop))
        #expect(await eventually { service.cancelledDecisions == 1 })
        // Freigegeben: nichts geht von selbst weiter.
        robot.change { $0.estopActive = false }
        await settle()
        #expect(c.flow.phase == .ended(.emergencyStop))
        #expect(robot.drives.isEmpty && robot.cancels == 0 && service.log.count == 2)
    }

    /// Die Fristen laufen auch, wenn von Amadeus gerade nichts Neues kommt.
    @Test
    func aForgottenProposalExpiresWithoutAnyEvent() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.decide = { _ in ["art": "fahre", "raum_id": "bad", "text": ""] }
        service.now = Date(timeIntervalSinceReferenceDate: 800_000_000)
        c.submit("Fahr ins Bad")
        #expect(await eventually { c.flow.currentRoomID == "bad" })
        // 0,2 s vor Ablauf wird „Fahren“ frei, danach verfällt der Vorschlag.
        service.now = service.now?.addingTimeInterval(TextOrderPolicy.replyTimeout - 0.2)
        #expect(await eventually { c.proposalIsReadable })
        service.now = service.now?.addingTimeInterval(0.3)
        #expect(await eventually { c.flow.phase == .ended(.noReply) })
        #expect(!c.proposalIsReadable)
        #expect(robot.drives.isEmpty && service.log.count == 2)
    }

    // MARK: Probleme des Dienstes

    @Test
    func everyProblemOfTheServiceEndsTheOrderAndIsShown() async {
        struct Case {
            let problem: TextOrderServiceProblem
            let prepare: (FakeOrderService) -> Void
            /// Wie viele Anfragen hinausgehen: Nach einem Problem beim
            /// Zustand wird nicht mehr nach einer Entscheidung gefragt.
            let requests: Int
        }
        let cases = [
            Case(problem: .unreachable, prepare: { $0.statusError = URLError(.cannotConnectToHost) }, requests: 1),
            Case(problem: .unreachable, prepare: { $0.statusError = URLError(.timedOut) }, requests: 1),
            Case(problem: .blockedBySystem, prepare: {
                $0.statusError = URLError(.appTransportSecurityRequiresSecureConnection)
            }, requests: 1),
            Case(problem: .wrongCode, prepare: { $0.statusCode = 401 }, requests: 1),
            Case(problem: .notTheService, prepare: { $0.statusCode = 404 }, requests: 1),
            Case(problem: .notTheService, prepare: { $0.statusCode = 302 }, requests: 1),
            Case(problem: .modelNotReady("modell:9b"), prepare: { $0.modelIsReady = false }, requests: 1),
            Case(problem: .busy, prepare: { $0.decisionCode = 503 }, requests: 2),
            Case(problem: .noProposal("KI nicht erreichbar."), prepare: {
                $0.decide = { _ in ["art": "geht_nicht", "text": "KI nicht erreichbar.", "quelle": "rueckfall"] }
            }, requests: 2),
            Case(problem: .tooManyRequests, prepare: { $0.decisionCode = 429 }, requests: 2),
            Case(problem: .timedOut, prepare: { $0.decisionError = URLError(.timedOut) }, requests: 2),
            Case(problem: .unreachable, prepare: { $0.decisionError = URLError(.networkConnectionLost) }, requests: 2),
            Case(problem: .unusableAnswer("Die App kennt diese Art von Schritt nicht."), prepare: {
                $0.decide = { _ in ["art": "suche", "text": "Tasse"] }
            }, requests: 2),
            Case(problem: .notTheService, prepare: {
                $0.decide = { _ in ["art": "fertig", "text": String(repeating: "x", count: 70_000)] }
            }, requests: 2)
        ]
        for example in cases {
            let service = FakeOrderService()
            let robot = FakeRobot()
            let c = service.controller(robot)
            example.prepare(service)
            c.submit("Fahr ins Bad")
            #expect(await eventually { !c.flow.isActive }, "\(example.problem)")
            #expect(c.flow.phase == .ended(.service(example.problem)), "\(example.problem)")
            #expect(c.serviceState == .problem(example.problem))
            await settle()
            #expect(service.log.count == example.requests, "\(example.problem): \(service.log)")
            #expect(robot.drives.isEmpty)
            // Die nächste Frage geht wieder.
            #expect(TextOrderPolicy.startBlockingReason(robot.situation) == nil)
        }
    }

    @Test
    func requestsHaveTheirTimeLimits() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        service.decide = { _ in ["art": "fertig", "text": "ok"] }
        c.submit("Fahr ins Bad")
        #expect(await eventually { !c.flow.isActive })
        #expect(service.timeouts == [TextOrderClient.statusTimeout, TextOrderClient.decisionTimeout])
    }

    @Test
    func theStateOfTheServiceIsAskedAndShown() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        #expect(c.serviceState == .unknown)
        await c.checkService()
        #expect(c.serviceState == .ready(modelName: "modell:9b"))
        service.modelIsReady = false
        await c.checkService()
        #expect(c.serviceState == .problem(.modelNotReady("modell:9b")))
        service.statusError = URLError(.cannotConnectToHost)
        await c.checkService()
        #expect(c.serviceState == .problem(.unreachable))
        #expect(service.log == ["GET /v1/zustand", "GET /v1/zustand", "GET /v1/zustand"])

        // Arbeitet der Dienst noch an einer früheren Frage, ist er trotzdem
        // bereit: Er lässt die neue kurz warten.
        service.statusError = nil
        service.modelIsReady = true
        service.isBusy = true
        await c.checkService()
        #expect(c.serviceState == .ready(modelName: "modell:9b"))
        c.submit("Fahr ins Bad")
        #expect(await eventually { c.flow.phase == .ended(.finished("ok")) })
        service.isBusy = false
        service.statusError = URLError(.cannotConnectToHost)
        await c.checkService()

        // Läuft nur, solange die Karte zu sehen ist.
        let before = service.log.count
        service.statusError = nil
        service.modelIsReady = true
        let watch = Task { await c.watchService() }
        #expect(await eventually { c.serviceState == .ready(modelName: "modell:9b") })
        watch.cancel()
        await watch.value
        #expect(service.log.count == before + 1)
    }

    /// Kontrollzentrum auf und zu: Die App meldet sich noch einmal als
    /// „vorn“, ohne dass der Reiter verlassen wurde.
    @Test
    func startingAgainChangesNothing() async {
        let service = FakeOrderService()
        let robot = FakeRobot()
        let c = service.controller(robot)
        await c.checkService()
        service.decide = { _ in ["art": "fahre", "raum_id": "bad", "text": ""] }
        c.submit("Fahr ins Bad")
        #expect(await eventually { c.proposalIsReadable })
        let before = c.flow
        c.start(robot: robot)
        #expect(c.flow == before && c.proposalIsReadable)
        #expect(c.serviceState == .ready(modelName: "modell:9b"))
        #expect(robot.isObserved)
        let watched = c.serviceWatchID
        c.start(robot: robot)
        #expect(c.serviceWatchID == watched)
        c.confirm()
        robot.driveRuns("bad")
        #expect(robot.drives == ["bad"])
        guard case .driving = c.flow.phase else {
            Issue.record("Fahrt erwartet, war \(c.flow.phase)")
            return
        }
        // War die App wirklich weg, wird der Dienst neu gefragt, statt die
        // alte Auskunft stehen zu lassen.
        c.stop(.background)
        #expect(c.serviceState == .ready(modelName: "modell:9b"))
        c.start(robot: robot)
        #expect(c.serviceState == .unknown && c.serviceWatchID != watched)
        // Wurde die Einstellung inzwischen gelöscht, gilt das sofort.
        service.stored = nil
        c.endOrder()
        c.start(robot: robot)
        #expect(c.endpoint == nil && c.serviceState == .notConfigured)
    }

    // MARK: Einstellungen

    @Test
    func settingsAreCheckedStoredAndRemoved() async {
        let service = FakeOrderService()
        service.stored = nil
        let robot = FakeRobot()
        let c = service.controller(robot)
        #expect(c.endpoint == nil && c.serviceState == .notConfigured)
        c.submit("Fahr ins Bad")
        await c.checkService()
        #expect(c.flow == TextOrderFlow() && service.log.isEmpty, "Ohne Eintrag geht nichts hinaus")

        #expect(c.saveService(address: "", pairingCode: "ABCD-EFGH-JKMN")
            == TextOrderServiceAddress.Problem.empty.message)
        #expect(c.saveService(address: "beispiel.de", pairingCode: "ABCD-EFGH-JKMN")
            == TextOrderServiceAddress.Problem.notInHouse.message)
        #expect(c.saveService(address: "192.168.178.40", pairingCode: "ABCD") == TextOrderPairingCode.formatHint)
        #expect(c.endpoint == nil && service.stored == nil)

        #expect(c.saveService(address: " 192.168.178.40 ", pairingCode: "abcd efgh jkmn") == nil)
        let saved = TextOrderEndpoint(address: "http://192.168.178.40:8765", pairingCode: "ABCD-EFGH-JKMN")
        #expect(c.endpoint == saved && service.stored == saved && c.serviceState == .unknown)

        // Der Schlüsselbund macht nicht mit: Alles bleibt, wie es war.
        service.saveProblem = "Fehler -34018"
        #expect(c.saveService(address: "10.0.0.7", pairingCode: "2345-6789-WXYZ") == "Fehler -34018")
        #expect(c.endpoint == saved && service.stored == saved)

        // Während eines Auftrags bleibt die Einstellung, wie sie ist.
        service.saveProblem = nil
        service.holdsDecisions = true
        c.submit("Fahr ins Bad")
        #expect(c.flow.isActive)
        #expect(c.saveService(address: "10.0.0.7", pairingCode: "2345-6789-WXYZ") != nil)
        #expect(c.removeService() != nil)
        #expect(c.endpoint == saved)
        // Sofort beendet, noch bevor die Frage hinausging: Sie bleibt aus.
        c.endOrder()
        await settle()
        #expect(service.log.isEmpty)

        #expect(c.removeService() == nil)
        #expect(c.endpoint == nil && service.stored == nil && c.serviceState == .notConfigured)
        #expect(c.flow == TextOrderFlow())
        c.submit("Fahr ins Bad")
        await settle()
        #expect(service.log.isEmpty)
    }
}

// MARK: - Gegenstellen

/// Der Reiter „Karte“, gespielt: hält die Lage und zählt, was der Auftrag
/// auslöst.
@MainActor
private final class FakeRobot: TextOrderRobot {
    var situation = OrderRun().situation
    var blockingReasons: [String: String] = [:]
    var driveRefusal: String?
    private(set) var drives: [String] = []
    private(set) var cancels = 0
    private var handler: (@MainActor () -> Void)?
    private var outcomes = 0

    var isObserved: Bool { handler != nil }
    var textOrderSituation: TextOrderSituation { situation }

    func textOrderBlockingReason(roomID: String) -> String? {
        blockingReasons[roomID]
    }

    func sendTextOrderDrive(roomID: String) -> String? {
        if let driveRefusal { return driveRefusal }
        drives.append(roomID)
        situation.driveRequest = .pending
        return nil
    }

    func cancelTextOrderDrive() {
        // Wie `RobotMapController`: nur bei laufender Fahrt und nur, wenn
        // nicht schon ein Abbruch unterwegs ist.
        guard situation.canCancelDrive else { return }
        cancels += 1
        situation.driveRequest = .canceling
        situation.canCancelDrive = false
    }

    func onTextOrderChange(_ handler: @escaping @MainActor () -> Void) -> AnyCancellable {
        self.handler = handler
        return AnyCancellable { [weak self] in
            MainActor.assumeIsolated {
                self?.handler = nil
            }
        }
    }

    func change(_ update: (inout TextOrderSituation) -> Void) {
        update(&situation)
        handler?()
    }

    /// Amadeus hat den Auftrag angenommen und fährt.
    func driveRuns(_ roomID: String) {
        change {
            $0.driveRequest = .none
            $0.mission = .driving(roomID: roomID)
            $0.canCancelDrive = true
        }
    }

    func outcome(_ roomID: String, _ result: RoomDriveOutcome.Result) -> RoomDriveOutcome {
        outcomes += 1
        return RoomDriveOutcome(
            roomName: roomID, roomID: roomID, result: result, message: "",
            finishedAt: Date(timeIntervalSinceReferenceDate: 800_000_000 + Double(outcomes))
        )
    }
}

/// Der Auftragsdienst, gespielt: beantwortet Anfragen und zählt sie. Auch
/// `TextOrderMapFlowTests` nutzt ihn.
@MainActor
final class FakeOrderService {
    let endpoint = TextOrderEndpoint(address: "http://192.168.178.40:8765", pairingCode: "ABCD-EFGH-JKMN")
    lazy var stored: TextOrderEndpoint? = endpoint
    var saveProblem: String?

    var statusError: Error?
    var statusCode = 200
    var modelIsReady = true
    var isBusy = false
    var decisionError: Error?
    var decisionCode = 200
    /// Antwort auf eine Entscheidungsfrage, ohne Kennung und Schritt.
    var decide: ([String: Any]) -> [String: Any] = { _ in ["art": "fertig", "text": "ok"] }
    /// Entscheidungen nie beantworten (bis die App aufgibt).
    var holdsDecisions = false
    private(set) var heldDecisions = 0
    private(set) var cancelledDecisions = 0

    private(set) var log: [String] = []
    private(set) var codes: [String] = []
    private(set) var contentTypes: [String] = []
    private(set) var timeouts: [TimeInterval] = []
    private(set) var lastBody: [String: Any] = [:]
    private var orders = 0

    func controller(_ robot: any TextOrderRobot) -> TextOrderController {
        var seam = TextOrderControllerSeam()
        seam.client.send = { [weak self] request in
            guard let self else { throw CancellationError() }
            return try await self.answer(request)
        }
        seam.settings = TextOrderSettingsStore(
            load: { [weak self] in self?.stored },
            save: { [weak self] endpoint in
                guard let self else { return "weg" }
                if let problem = self.saveProblem { return problem }
                self.stored = endpoint
                return nil
            },
            remove: { [weak self] in self?.stored = nil }
        )
        seam.makeOrderID = { [weak self] in
            self?.nextOrderID() ?? "weg"
        }
        seam.now = { [weak self] in
            self?.now ?? Date()
        }
        let controller = TextOrderController(seam: seam)
        controller.start(robot: robot)
        return controller
    }

    /// Uhr des Auftrags; `nil`: die echte.
    var now: Date?

    private func nextOrderID() -> String {
        orders += 1
        return "auftrag-\(orders)"
    }

    private func answer(_ request: URLRequest) async throws -> TextOrderClient.Response {
        let path = request.url?.path ?? "?"
        #expect(request.url?.absoluteString == endpoint.address + path)
        log.append("\(request.httpMethod ?? "?") \(path)")
        codes.append(request.value(forHTTPHeaderField: "X-Kopplungscode") ?? "")
        contentTypes.append(request.value(forHTTPHeaderField: "Content-Type") ?? "")
        timeouts.append(request.timeoutInterval)
        switch path {
        case TextOrderProtocol.statusPath:
            if let statusError { throw statusError }
            return try response(statusCode, [
                "schema_version": 1, "dienst": "ki_auftraege", "bereit": modelIsReady,
                "modell": ["art": "lokal", "name": "modell:9b"], "beschaeftigt": isBusy
            ])
        case TextOrderProtocol.decisionPath:
            let body = try #require(
                try JSONSerialization.jsonObject(with: request.httpBody ?? Data()) as? [String: Any]
            )
            lastBody = body
            if holdsDecisions {
                heldDecisions += 1
                do {
                    try await Task.sleep(nanoseconds: 60_000_000_000)
                } catch {
                    cancelledDecisions += 1
                    throw error
                }
            }
            if let decisionError { throw decisionError }
            var answer = decide(body)
            answer["schema_version"] = 1
            answer["auftrag_id"] = body["auftrag_id"]
            answer["schritt"] = body["schritt"]
            return try response(decisionCode, answer)
        default:
            return TextOrderClient.Response(status: 404, body: Data())
        }
    }

    private func response(_ status: Int, _ object: [String: Any]) throws -> TextOrderClient.Response {
        TextOrderClient.Response(status: status, body: try JSONSerialization.data(withJSONObject: object))
    }
}

/// Wartet (höchstens `timeout` Sekunden Echtzeit), bis `condition` gilt.
/// Reichlich bemessen: Die geliehenen Macs bei GitHub stocken manchmal.
@MainActor
private func eventually(_ timeout: TimeInterval = 20, _ condition: () -> Bool) async -> Bool {
    let deadline = Date().addingTimeInterval(timeout)
    while !condition() {
        if Date() >= deadline { return false }
        try? await Task.sleep(nanoseconds: 2_000_000)
    }
    return true
}

/// Lässt offene Aufgaben laufen, bevor gezählt wird.
@MainActor
private func settle() async {
    try? await Task.sleep(nanoseconds: 60_000_000)
}
