import Foundation

// MARK: - Auftrag in Worten (ki_auftraege/KONZEPT.md, Stufe P-2)
//
// Christopher gibt einen Auftrag in Worten ein. Der Auftragsdienst auf dem
// KI-Rechner schlägt genau einen nächsten Schritt vor: einen Raum, eine
// Rückfrage, „fertig“ oder „geht nicht“. Gefahren wird erst nach „Fahren“,
// und dann über denselben Weg wie „Hinfahren“
// (`RobotMapController.driveToRoom`).
//
// Hier stehen nur Regeln, kein Netz und keine Ansicht:
// - Die KI berät und sendet nichts. Sie erfährt den Auftragstext, Raumnamen
//   und IDs, den Raum, in dem Amadeus steht, und Ergebnisse. Koordinaten,
//   Karte und Bilder verlassen die App nicht.
// - Nichts wird von selbst wiederholt oder fortgesetzt. Nach jedem Ende
//   beginnt erst „KI fragen“ einen neuen Auftrag.
// - Im Zweifel endet der Auftrag. „Hinfahren“, „Fahrt abbrechen“ und NOT-AUS
//   arbeiten unabhängig davon wie immer.

// MARK: Vertrag mit dem Auftragsdienst

/// Grenzen des Vertrags, dieselben Zahlen wie in
/// `ki_auftraege/auftrag/vertrag.py`. Der Test
/// `limitsMatchThePythonContract` liest die Python-Datei und vergleicht.
enum TextOrderLimits {
    static let schemaVersion = 1
    static let maximumRequestBytes = 32 * 1_024
    /// Längen zählen Unicode-Zeichen wie `len()` in Python (`unicodeScalars`).
    static let maximumOrderLength = 500
    static let maximumRooms = 40
    static let maximumRoomNameLength = 80
    static let maximumIDLength = 64
    static let maximumMessageLength = 200
    static let maximumTextLength = 300
    /// Höchstens so viele Schritte je Auftrag; „fertig“ zählt als Schritt.
    static let maximumSteps = 6
    static let maximumQuestions = 2
    /// Scheitert dieselbe Fahrt so oft, endet der Auftrag ohne die KI.
    static let maximumFailuresPerRoom = 2
}

/// Ein Raum mit Fahrziel, wie ihn die KI sieht: ID und Name, sonst nichts.
struct TextOrderRoom: Codable, Equatable, Sendable {
    let id: String
    let name: String
}

/// In welchem Raum Amadeus steht. `isConfirmed` nur bei frisch bestätigtem
/// Standort; dann schlägt der Dienst diesen Raum nicht vor.
struct TextOrderLocation: Equatable, Sendable {
    let roomID: String?
    let isConfirmed: Bool

    static let unknown = TextOrderLocation(roomID: nil, isConfirmed: false)
}

/// Ergebnis einer vorgeschlagenen Fahrt in den Worten des Vertrags.
enum TextOrderDriveResult: String, Codable, Equatable, Sendable {
    case arrived = "angekommen"
    case failed = "fehlgeschlagen"
    /// Abgebrochen („Fahrt abbrechen“, NOT-AUS).
    case stopped = "beendet"
    /// „Nein“ zum Vorschlag.
    case declined = "abgelehnt"
}

/// Was in diesem Auftrag schon geschah. Der Dienst hat kein Gedächtnis; die
/// App schickt den Verlauf jedes Mal mit.
enum TextOrderHistoryEntry: Equatable, Sendable {
    case drive(step: Int, roomID: String, result: TextOrderDriveResult, message: String)
    case question(step: Int, question: String, answer: String)
}

/// Eine Frage an den Dienst: Was ist der nächste Schritt?
struct TextOrderRequest: Equatable, Sendable {
    let orderID: String
    let step: Int
    let text: String
    let rooms: [TextOrderRoom]
    let location: TextOrderLocation
    let history: [TextOrderHistoryEntry]
}

/// Antwort des Dienstes: genau ein Schritt.
struct TextOrderDecision: Equatable, Sendable {
    enum Action: Equatable, Sendable {
        case drive(roomID: String, reason: String)
        case question(String)
        case finished(String)
        case impossible(String)
    }

    let orderID: String
    let step: Int
    let action: Action
}

enum TextOrderText {
    /// Wie `saeubern` in `vertrag.py`: Steuerzeichen und Leerraum werden zu
    /// einem Leerzeichen, unsichtbare Formatzeichen entfallen, der Rest wird
    /// auf `maximumLength` Unicode-Zeichen gekürzt.
    static func clean(_ text: String, maximumLength: Int) -> String {
        var result = String.UnicodeScalarView()
        var spacePending = false
        for scalar in text.precomposedStringWithCanonicalMapping.unicodeScalars {
            switch scalar.properties.generalCategory {
            case .control, .lineSeparator, .paragraphSeparator, .spaceSeparator:
                spacePending = true
            case .format, .privateUse, .surrogate, .unassigned:
                continue
            default:
                if spacePending, !result.isEmpty {
                    result.append(" ")
                }
                spacePending = false
                result.append(scalar)
            }
        }
        var shortened = Array(result.prefix(maximumLength))
        while shortened.last == " " {
            shortened.removeLast()
        }
        var text = String.UnicodeScalarView()
        text.append(contentsOf: shortened)
        return String(text)
    }

    static func length(of text: String) -> Int {
        text.unicodeScalars.count
    }
}

// MARK: Lage von Amadeus

/// Momentaufnahme des Reiters „Karte“ für die Regeln des Auftrags. Alle
/// Werte stammen aus dem vorhandenen Karten-Controller; hier kommt keine
/// eigene Auswertung der Verbindung dazu.
struct TextOrderSituation: Equatable, Sendable {
    /// Was der Missionsstatus über laufende Fahrten sagt.
    enum Mission: Equatable, Sendable {
        /// Kein oder kein frischer Status.
        case unknown
        /// Frischer Status, keine Mission läuft.
        case idle
        /// Eine Raumfahrt läuft (Raum-ID aus dem Auftrag, sofern genannt).
        case driving(roomID: String?)
        /// Eine andere Mission läuft.
        case other

        init(status: MissionStatus?, isFresh: Bool) {
            guard isFresh, let status, let state = status.state else {
                self = .unknown
                return
            }
            if RoomDrivePolicy.isRunningRoomDrive(status) {
                self = .driving(roomID: status.activeCommand?.roomID)
            } else if RoomDrivePolicy.idleStates.contains(state) {
                self = .idle
            } else {
                self = .other
            }
        }

        var isRunning: Bool {
            switch self {
            case .driving, .other:
                return true
            case .unknown, .idle:
                return false
            }
        }
    }

    /// Eigene Anfrage der App an den mission_manager.
    enum DriveRequest: Equatable, Sendable {
        /// Keine offene Anfrage (Ruhe, angenommen oder nichts gesendet).
        case none
        /// „Hinfahren“ gesendet, Bestätigung steht aus.
        case pending
        /// „Fahrt abbrechen“ gesendet, Bestätigung steht aus.
        case canceling
        case refused(String)
        case unconfirmed
    }

    var connectionUp: Bool
    /// `/safety/estop` meldet frisch „aktiv“. Unbekannt zählt nicht als
    /// aktiv; dann sperrt schon `blockingReason` das Fahren.
    var estopActive: Bool
    var mission: Mission
    var driveRequest: DriveRequest
    /// „Fahrt abbrechen“ ist möglich (`RoomDrivePolicy.canCancel`): Eine
    /// Mission läuft, und kein Abbruch ist unterwegs.
    var canCancelDrive: Bool
    /// Zuletzt gemeldetes Ende einer Raumfahrt.
    var lastOutcome: RoomDriveOutcome?
    /// Live-Karte und Raumbeschriftung passen zusammen. Sonst ist `rooms`
    /// leer, weil gerade nichts bekannt ist, nicht weil es keine Räume gäbe.
    var roomsAreKnown: Bool
    /// Räume der Live-Karte mit Fahrziel.
    var rooms: [TextOrderRoom]
    var location: TextOrderLocation
    /// Allgemeine Sperre von „Hinfahren“
    /// (`RoomDrivePolicy.blockingReason(_:)`), ohne Raumbezug.
    var blockingReason: String?

    /// Räume, die die KI vorschlagen darf: nur solche mit Fahrziel. Ein Name
    /// aus lauter unsichtbaren Zeichen wird durch die ID ersetzt, sonst
    /// lehnte der Dienst die ganze Anfrage ab.
    static func rooms(from rooms: [SemanticRoom]) -> [TextOrderRoom] {
        rooms.filter { $0.navigationGoal != nil }.map { room in
            let name = TextOrderText.clean(
                room.name,
                maximumLength: TextOrderLimits.maximumRoomNameLength
            )
            return TextOrderRoom(id: room.id, name: name.isEmpty ? room.id : name)
        }
    }

    /// Der Raum, in dem der Punkt steht. Liegt er in keinem oder in mehreren
    /// Räumen, oder hat der Raum kein Fahrziel, ist der Raum unbekannt: Eine
    /// falsche Angabe sperrte beim Dienst einen erlaubten Vorschlag.
    static func location(
        marker: RobotPoseMarkerState,
        rooms: [SemanticRoom]
    ) -> TextOrderLocation {
        guard case let .visible(pose, confirmation) = marker else { return .unknown }
        let containing = rooms.filter {
            SemanticGeometry.contains(pose.position, in: $0.polygon)
        }
        guard containing.count == 1, let room = containing.first, room.navigationGoal != nil else {
            return .unknown
        }
        return TextOrderLocation(roomID: room.id, isConfirmed: confirmation == .confirmed)
    }
}

// MARK: Ende eines Auftrags

/// Warum der Auftragsdienst keine brauchbare Antwort gab.
enum TextOrderServiceProblem: Error, Equatable, Sendable {
    /// Keine Adresse oder kein Kopplungscode eingestellt.
    case notConfigured
    /// Niemand antwortet unter der Adresse.
    case unreachable
    /// Der Dienst ist da, aber die Antwort kam nicht rechtzeitig.
    case timedOut
    case wrongCode
    case busy
    case tooManyRequests
    /// Der Dienst antwortet, das Modell ist nicht bereit (Name).
    case modelNotReady(String)
    /// Unter der Adresse antwortet etwas anderes.
    case notTheService
    /// iOS verbietet die unverschlüsselte Verbindung zu dieser Adresse.
    case blockedBySystem
    /// Der Dienst hat die Anfrage nicht verstanden (Stelle und Grund).
    case requestRefused(String)
    /// Die Antwort passt nicht zum Vertrag (Grund).
    case unusableAnswer(String)
    /// Der Dienst hat von seinem Modell keinen brauchbaren Vorschlag bekommen
    /// (`quelle` ist „rueckfall“): Das ist kein Urteil der KI über den Auftrag.
    case noProposal(String)
}

/// Warum ein Auftrag zu Ende ist. Nach jedem Ende wird nichts fortgesetzt.
enum TextOrderEnd: Equatable, Sendable {
    /// Die KI meldet „fertig“.
    case finished(String)
    /// Die KI meldet „geht nicht“.
    case impossible(String)
    /// „Nein“ zum Vorschlag.
    case declined
    /// „Auftrag beenden“; `stopsDrive`: während einer Fahrt, die dabei auch
    /// anhalten soll.
    case byUser(stopsDrive: Bool)
    case emergencyStop
    case connectionLost(whileDriving: Bool)
    /// Der Reiter „Karte“ wurde verlassen.
    case leftTab(whileDriving: Bool)
    /// Die App war nicht mehr vorn (andere App, iPhone gesperrt).
    case inBackground(whileDriving: Bool)
    /// Während die KI gefragt war, begann eine andere Fahrt.
    case otherDrive
    /// Niemand hat auf den Vorschlag oder die Rückfrage geantwortet.
    case noReply
    case service(TextOrderServiceProblem)
    case stepLimit
    case failedTwice(roomName: String)
    /// Die Fahrt wurde abgebrochen (Meldung des Roboters). `arrived`: Der
    /// Abbruch kam zu spät, Amadeus war schon am Ziel.
    case driveStopped(arrived: Bool, message: String)
    /// Der mission_manager hat den Raumauftrag abgelehnt (Grund).
    case driveRefused(String)
    case driveUnconfirmed
    /// Amadeus meldet keine Fahrt mehr, aber auch kein Ergebnis.
    case driveEndUnknown
    case noRooms
    /// Die Räume waren für die nächste Frage gerade nicht bekannt.
    case roomsUnknown
}

// MARK: Ablauf

/// Ablauf eines Auftrags in Worten. Reiner Zustand: Jedes Ereignis liefert
/// höchstens eine Handlung (`Effect`); der Controller führt sie genau einmal
/// aus.
struct TextOrderFlow: Equatable, Sendable {
    /// „KI schlägt vor: …“. Noch ist nichts gesendet.
    struct Proposal: Equatable, Sendable {
        let roomID: String
        let roomName: String
        let reason: String
        /// Uhr der App, als der Vorschlag erschien (`minimumReadingTime`).
        let shownAt: Date
        /// Warum das letzte „Fahren“ nichts gesendet hat.
        var problem: String?
    }

    /// Eine Fahrt dieses Auftrags, nach „Fahren“.
    struct Drive: Equatable, Sendable {
        let proposal: Proposal
        /// Gemeldetes Ende der vorigen Fahrt beim Senden. Erst ein anderes
        /// gehört zu dieser Fahrt.
        let previousOutcome: RoomDriveOutcome?
        /// „Fahrt abbrechen“ wurde während dieser Fahrt gesendet. Dann endet
        /// der Auftrag auch, wenn Amadeus noch ankommt.
        var cancelRequested = false

        var roomID: String { proposal.roomID }
        var roomName: String { proposal.roomName }
    }

    enum Phase: Equatable, Sendable {
        case idle
        /// Die KI ist gefragt.
        case asking(since: Date)
        case proposal(Proposal)
        /// Rückfrage der KI.
        case question(String)
        /// „Fahren“ getippt, Raumauftrag gesendet, Bestätigung steht aus.
        case driveRequested(Drive)
        case driving(Drive)
        case ended(TextOrderEnd)
    }

    /// Ein Schritt des Auftrags: für das Protokoll in der Karte und als
    /// Verlauf für die KI.
    struct Step: Equatable, Sendable, Identifiable {
        enum Content: Equatable, Sendable {
            case drive(DriveStep)
            /// `answer` ist `nil`, solange die Antwort fehlt.
            case question(text: String, answer: String?)
        }

        struct DriveStep: Equatable, Sendable {
            let roomID: String
            let roomName: String
            /// „Fahren“ wurde getippt und der Raumauftrag gesendet.
            var wasSent = false
            /// `nil`, solange kein Ergebnis gemeldet ist. Endet der Auftrag
            /// vorher (z. B. NOT-AUS), bleibt es dabei: Die App behauptet kein
            /// Ergebnis, das sie nicht kennt.
            var result: TextOrderDriveResult?
            var message = ""
        }

        let number: Int
        var content: Content

        var id: Int { number }
    }

    /// Was der Controller jetzt genau einmal tun soll.
    enum Effect: Equatable, Sendable {
        /// Den Auftragsdienst fragen.
        case ask(TextOrderRequest)
        /// `driveToRoom(id:)` aufrufen, derselbe Weg wie „Hinfahren“.
        case drive(roomID: String)
        /// `cancelRoomDrive()` aufrufen, derselbe Weg wie „Fahrt abbrechen“.
        case cancelDrive
    }

    private(set) var phase: Phase = .idle
    private(set) var orderID = ""
    private(set) var text = ""
    /// Laufender Schritt, ab 1.
    private(set) var stepNumber = 0
    private(set) var steps: [Step] = []
    /// Seit wann der offene Vorschlag oder die offene Rückfrage dasteht.
    private(set) var waitingSince: Date?
    /// Wann der letzte Auftrag endete.
    private(set) var endedAt: Date?

    init() {}

    /// Ein Auftrag läuft (auch während auf eine Antwort gewartet wird).
    var isActive: Bool {
        switch phase {
        case .idle, .ended:
            return false
        case .asking, .proposal, .question, .driveRequested, .driving:
            return true
        }
    }

    var isAsking: Bool {
        if case .asking = phase { return true }
        return false
    }

    /// Raum, um den es gerade geht (Vorschlag oder Fahrt), für die Karte.
    var currentRoomID: String? {
        switch phase {
        case let .proposal(proposal):
            return proposal.roomID
        case let .driveRequested(drive), let .driving(drive):
            return drive.roomID
        case .idle, .asking, .question, .ended:
            return nil
        }
    }

    /// Wann der offene Vorschlag oder die offene Rückfrage verfällt. Ein
    /// vergessener Vorschlag soll nicht Stunden später noch „Fahren“ anbieten.
    var expiresAt: Date? {
        switch phase {
        case .proposal, .question:
            return waitingSince?.addingTimeInterval(TextOrderPolicy.replyTimeout)
        case .idle, .asking, .driveRequested, .driving, .ended:
            return nil
        }
    }

    // MARK: Tippen

    /// „KI fragen“. Ohne Wirkung, solange ein Auftrag läuft oder
    /// `TextOrderPolicy` etwas dagegen hat.
    mutating func start(
        text input: String,
        orderID newID: String,
        situation: TextOrderSituation,
        now: Date
    ) -> Effect? {
        guard !isActive,
              TextOrderPolicy.startBlockingReason(situation) == nil,
              TextOrderPolicy.draftState(input) == .ready else {
            return nil
        }
        orderID = newID
        text = TextOrderText.clean(input, maximumLength: TextOrderLimits.maximumOrderLength)
        stepNumber = 0
        steps = []
        return askNext(situation: situation, now: now)
    }

    /// „Fahren“. `roomBlockingReason` ist dieselbe Prüfung wie vor
    /// „Hinfahren“ zu diesem Raum (`roomDriveBlockingReason(for:)`).
    mutating func confirm(
        situation: TextOrderSituation,
        roomBlockingReason: String?,
        now: Date
    ) -> Effect? {
        guard case var .proposal(proposal) = phase,
              TextOrderPolicy.isReadable(shownAt: proposal.shownAt, now: now),
              stillActive(in: situation, now: now) else {
            return nil
        }
        if let roomBlockingReason {
            proposal.problem = "Nicht gesendet: \(roomBlockingReason)"
            phase = .proposal(proposal)
            return nil
        }
        proposal.problem = nil
        updateDriveStep { $0.wasSent = true }
        phase = .driveRequested(Drive(proposal: proposal, previousOutcome: situation.lastOutcome))
        return .drive(roomID: proposal.roomID)
    }

    /// `driveToRoom` hat doch nichts gesendet: Der Vorschlag steht wieder da,
    /// mit dem Grund. Nichts wird von selbst wiederholt.
    mutating func driveWasNotSent(reason: String) {
        guard case let .driveRequested(drive) = phase else { return }
        var proposal = drive.proposal
        proposal.problem = reason
        updateDriveStep { $0.wasSent = false }
        phase = .proposal(proposal)
    }

    /// „Nein“: Der Auftrag endet, die KI wird nicht noch einmal gefragt.
    mutating func decline(now: Date) {
        guard case .proposal = phase else { return }
        updateDriveStep { $0.result = .declined }
        end(.declined, now: now)
    }

    /// „Antworten“ auf eine Rückfrage. Eine leere Antwort bleibt ohne Wirkung.
    mutating func answer(
        _ input: String,
        situation: TextOrderSituation,
        now: Date
    ) -> Effect? {
        guard case let .question(question) = phase,
              TextOrderPolicy.draftState(input) == .ready,
              stillActive(in: situation, now: now) else {
            return nil
        }
        let answer = TextOrderText.clean(input, maximumLength: TextOrderLimits.maximumOrderLength)
        if let index = steps.lastIndex(where: { $0.number == stepNumber }) {
            steps[index].content = .question(text: question, answer: answer)
        }
        return askNext(situation: situation, now: now)
    }

    /// „Auftrag beenden“ geht immer, außer in den höchstens 2,5 s zwischen
    /// dem Senden von „Fahren“ und der Bestätigung: Ein Abbruch ist dann noch
    /// nicht möglich, und Amadeus führe trotz „beendet“ los. Während einer
    /// Fahrt hält „Auftrag beenden“ auch Amadeus an.
    var canEndByUser: Bool {
        if case .driveRequested = phase { return false }
        return isActive
    }

    mutating func endByUser(now: Date) -> Effect? {
        guard canEndByUser else { return nil }
        if case .driving = phase {
            end(.byUser(stopsDrive: true), now: now)
            // Auch wenn „Fahrt abbrechen“ schon getippt wurde: Der Abbruch
            // kann verloren gegangen sein. Ist er noch unterwegs, sendet
            // `cancelTextOrderDrive` nichts doppelt.
            return .cancelDrive
        }
        end(.byUser(stopsDrive: false), now: now)
        return nil
    }

    /// Warum der Reiter „Karte“ nicht mehr zu sehen ist.
    enum Leaving: Equatable, Sendable {
        case tab
        case background
    }

    /// Reiter verlassen oder App im Hintergrund. Eine laufende Fahrt geht wie
    /// heute zu Ende; einen weiteren Schritt gibt es nicht.
    mutating func leave(_ leaving: Leaving, now: Date) {
        guard isActive else { return }
        switch leaving {
        case .tab:
            end(.leftTab(whileDriving: driveMayBeRunning), now: now)
        case .background:
            end(.inBackground(whileDriving: driveMayBeRunning), now: now)
        }
    }

    // MARK: Antwort der KI

    /// Antwort des Dienstes auf die Frage zu `step`. Eine späte Antwort oder
    /// eine auf einen anderen Auftrag bleibt ohne Wirkung.
    mutating func receive(
        _ answer: Result<TextOrderDecision, TextOrderServiceProblem>,
        for request: TextOrderRequest,
        situation: TextOrderSituation,
        now: Date
    ) {
        guard isAsking, request.orderID == orderID, request.step == stepNumber,
              stillActive(in: situation, now: now) else {
            return
        }
        switch answer {
        case let .failure(problem):
            end(.service(problem), now: now)
        case let .success(decision):
            guard decision.orderID == orderID, decision.step == stepNumber else {
                end(.service(.unusableAnswer("Sie gehört zu einem anderen Auftrag.")), now: now)
                return
            }
            accept(decision.action, offered: request.rooms, now: now)
        }
    }

    private mutating func accept(
        _ action: TextOrderDecision.Action,
        offered rooms: [TextOrderRoom],
        now: Date
    ) {
        switch action {
        case let .drive(roomID, reason):
            // Zweite Prüfung nach der im Dienst: Die KI darf nur wählen, was
            // die App ihr genannt hat. Der Name kommt aus der App. Ob es den
            // Raum jetzt noch gibt, sagt wie bei „Hinfahren“ die Sperre.
            guard let room = rooms.first(where: { $0.id == roomID }) else {
                end(
                    .service(.unusableAnswer("Der vorgeschlagene Raum steht nicht in der Raumliste.")),
                    now: now
                )
                return
            }
            guard failures(inRoom: roomID) < TextOrderLimits.maximumFailuresPerRoom else {
                end(.failedTwice(roomName: room.name), now: now)
                return
            }
            waitingSince = now
            steps.append(Step(number: stepNumber, content: .drive(
                Step.DriveStep(roomID: roomID, roomName: room.name)
            )))
            phase = .proposal(Proposal(
                roomID: roomID,
                roomName: room.name,
                reason: reason,
                shownAt: now,
                problem: nil
            ))
        case let .question(question):
            guard questionCount < TextOrderLimits.maximumQuestions else {
                end(.service(.unusableAnswer("Die KI hat zu oft zurückgefragt.")), now: now)
                return
            }
            waitingSince = now
            steps.append(Step(number: stepNumber, content: .question(text: question, answer: nil)))
            phase = .question(question)
        case let .finished(text):
            end(.finished(text), now: now)
        case let .impossible(text):
            end(.impossible(text), now: now)
        }
    }

    // MARK: Neue Lage

    /// Vor jedem Tippen und vor jeder Antwort der KI: Gelten die Regeln, die
    /// den Auftrag ohne die KI beenden, mit dem neuesten Stand noch nicht? Nur
    /// für Phasen ohne eigene Fahrt; dort liefert `observe` keine Handlung.
    private mutating func stillActive(in situation: TextOrderSituation, now: Date) -> Bool {
        _ = observe(situation, now: now)
        return isActive
    }

    /// Jede Änderung im Reiter „Karte“: zuerst die Regeln, die den Auftrag
    /// ohne die KI beenden, dann der Fortschritt der eigenen Fahrt.
    mutating func observe(_ situation: TextOrderSituation, now: Date) -> Effect? {
        guard isActive else { return nil }
        if situation.estopActive {
            end(.emergencyStop, now: now)
            return nil
        }
        guard situation.connectionUp else {
            end(.connectionLost(whileDriving: driveMayBeRunning), now: now)
            return nil
        }
        switch phase {
        case .idle, .ended:
            return nil
        case .asking, .proposal, .question:
            // Eine andere Fahrt (von Hand über „Hinfahren“ oder von einem
            // anderen Gerät) ändert die Lage, nach der die KI gefragt war.
            if situation.mission.isRunning || situation.driveRequest == .pending {
                end(.otherDrive, now: now)
            } else if let expiresAt, now >= expiresAt {
                end(.noReply, now: now)
            }
            return nil
        case let .driveRequested(drive):
            return observeRequestedDrive(drive, situation: situation, now: now)
        case let .driving(drive):
            return observeRunningDrive(drive, situation: situation, now: now)
        }
    }

    private mutating func observeRequestedDrive(
        _ drive: Drive,
        situation: TextOrderSituation,
        now: Date
    ) -> Effect? {
        if let outcome = newOutcome(of: drive, in: situation) {
            return finish(drive, with: outcome, situation: situation, now: now)
        }
        if situation.mission == .driving(roomID: drive.roomID) {
            phase = .driving(drive)
            return observeRunningDrive(drive, situation: situation, now: now)
        }
        switch situation.driveRequest {
        case .pending, .canceling:
            return nil
        case let .refused(reason):
            updateDriveStep {
                $0.result = .failed
                $0.message = reason
            }
            end(.driveRefused(reason), now: now)
        case .unconfirmed:
            end(.driveUnconfirmed, now: now)
        case .none:
            end(.driveEndUnknown, now: now)
        }
        return nil
    }

    private mutating func observeRunningDrive(
        _ current: Drive,
        situation: TextOrderSituation,
        now: Date
    ) -> Effect? {
        var drive = current
        if situation.driveRequest == .canceling, !drive.cancelRequested {
            drive.cancelRequested = true
            phase = .driving(drive)
        }
        if let outcome = newOutcome(of: drive, in: situation) {
            return finish(drive, with: outcome, situation: situation, now: now)
        }
        switch situation.mission {
        case .unknown:
            // Kein frischer Status: warten. Reißt die Verbindung ab, endet
            // der Auftrag oben.
            return nil
        case .driving(roomID: drive.roomID):
            return nil
        case .idle, .driving, .other:
            end(.driveEndUnknown, now: now)
            return nil
        }
    }

    private func newOutcome(of drive: Drive, in situation: TextOrderSituation) -> RoomDriveOutcome? {
        guard let outcome = situation.lastOutcome,
              outcome != drive.previousOutcome,
              outcome.roomID == drive.roomID else {
            return nil
        }
        return outcome
    }

    private mutating func finish(
        _ drive: Drive,
        with outcome: RoomDriveOutcome,
        situation: TextOrderSituation,
        now: Date
    ) -> Effect? {
        let message = TextOrderText.clean(
            outcome.message,
            maximumLength: TextOrderLimits.maximumMessageLength
        )
        let result: TextOrderDriveResult
        switch outcome.result {
        case .arrived:
            result = .arrived
        case .failed:
            result = .failed
        case .canceled:
            result = .stopped
        }
        updateDriveStep {
            $0.result = result
            $0.message = message
        }
        guard result != .stopped, !drive.cancelRequested else {
            end(.driveStopped(arrived: result == .arrived, message: message), now: now)
            return nil
        }
        guard failures(inRoom: drive.roomID) < TextOrderLimits.maximumFailuresPerRoom else {
            end(.failedTwice(roomName: drive.roomName), now: now)
            return nil
        }
        return askNext(situation: situation, now: now)
    }

    // MARK: Nächste Frage

    private mutating func askNext(situation: TextOrderSituation, now: Date) -> Effect? {
        guard stepNumber < TextOrderLimits.maximumSteps else {
            end(.stepLimit, now: now)
            return nil
        }
        guard situation.roomsAreKnown else {
            end(.roomsUnknown, now: now)
            return nil
        }
        guard !situation.rooms.isEmpty else {
            end(.noRooms, now: now)
            return nil
        }
        stepNumber += 1
        phase = .asking(since: now)
        return .ask(TextOrderRequest(
            orderID: orderID,
            step: stepNumber,
            text: text,
            rooms: situation.rooms,
            location: situation.location,
            history: history
        ))
    }

    /// Nur abgeschlossene Schritte; der Dienst verlangt aufsteigende Nummern.
    private var history: [TextOrderHistoryEntry] {
        steps.compactMap { step in
            switch step.content {
            case let .drive(drive):
                return drive.result.map {
                    .drive(step: step.number, roomID: drive.roomID, result: $0, message: drive.message)
                }
            case let .question(text, answer):
                return answer.map {
                    .question(step: step.number, question: text, answer: $0)
                }
            }
        }
    }

    private var questionCount: Int {
        steps.filter { step in
            if case .question = step.content { return true }
            return false
        }.count
    }

    private func failures(inRoom roomID: String) -> Int {
        steps.filter { step in
            if case let .drive(drive) = step.content {
                return drive.roomID == roomID && drive.result == .failed
            }
            return false
        }.count
    }

    /// Fährt Amadeus gerade für diesen Auftrag, oder ist es möglich?
    private var driveMayBeRunning: Bool {
        switch phase {
        case .driveRequested, .driving:
            return true
        case .idle, .asking, .proposal, .question, .ended:
            return false
        }
    }

    /// Ändert die Fahrt des laufenden Schritts.
    private mutating func updateDriveStep(_ change: (inout Step.DriveStep) -> Void) {
        guard let index = steps.lastIndex(where: { $0.number == stepNumber }),
              case var .drive(drive) = steps[index].content else {
            return
        }
        change(&drive)
        steps[index].content = .drive(drive)
    }

    private mutating func end(_ reason: TextOrderEnd, now: Date) {
        phase = .ended(reason)
        endedAt = now
    }
}

// MARK: Regeln vor dem Tippen

/// Zustand eines Textfelds (Auftrag oder Antwort auf eine Rückfrage).
enum TextOrderDraftState: Equatable, Sendable {
    case empty
    case ready
    case tooLong
}

enum TextOrderPolicy {
    /// So lange ist „Fahren“ nach dem Erscheinen eines Vorschlags noch
    /// gesperrt. Sonst träfe ein Tippen, das dem Knopf davor an derselben
    /// Stelle galt, ungewollt „Fahren“.
    static let minimumReadingTime: TimeInterval = 1
    /// So lange wartet ein Vorschlag oder eine Rückfrage auf Antwort. Der
    /// Bildschirm bleibt so lange an.
    static let replyTimeout: TimeInterval = 300

    static let noRoomsReason = "Noch kein Raum mit Fahrziel auf dieser Karte."
    static let tooManyRoomsReason =
        "Mehr als \(TextOrderLimits.maximumRooms) Räume mit Fahrziel kann der Auftragsdienst nicht."

    static func isReadable(shownAt: Date, now: Date) -> Bool {
        let age = now.timeIntervalSince(shownAt)
        // Eine zurückgestellte Uhr (negativ) sperrt nicht dauerhaft.
        return age >= minimumReadingTime || age < 0
    }

    /// Warum gerade kein Auftrag beginnen kann, oder `nil`. „KI fragen“ geht
    /// genau dann, wenn auch „Hinfahren“ grundsätzlich ginge.
    static func startBlockingReason(_ situation: TextOrderSituation) -> String? {
        if let reason = situation.blockingReason {
            return reason
        }
        guard situation.roomsAreKnown else {
            return MapActionBarPolicy.hintRoomsUnknown
        }
        guard !situation.rooms.isEmpty else {
            return noRoomsReason
        }
        guard situation.rooms.count <= TextOrderLimits.maximumRooms else {
            return tooManyRoomsReason
        }
        return nil
    }

    static func draftState(_ text: String) -> TextOrderDraftState {
        let clean = TextOrderText.clean(text, maximumLength: .max)
        guard !clean.isEmpty else { return .empty }
        return TextOrderText.length(of: clean) <= TextOrderLimits.maximumOrderLength
            ? .ready
            : .tooLong
    }

    /// „Senden“ auf der Tastatur fügt in ein mehrzeiliges Feld nur einen
    /// Zeilenumbruch ein, dort, wo die Schreibmarke steht. Liefert den Text
    /// ohne ihn, oder `nil`, wenn das kein Tippen auf „Senden“ war (nichts
    /// Neues, mehrere Zeilen oder ein längerer Text eingefügt). Ein paar
    /// Zeichen Unterschied sind erlaubt: Mit dem Umbruch übernimmt die
    /// Tastatur oft noch einen Verbesserungsvorschlag.
    static func textWithoutReturn(old: String, new: String) -> String? {
        let old = Array(old)
        var new = Array(new)
        guard new.filter(\.isNewline).count == old.filter(\.isNewline).count + 1 else { return nil }
        let common = zip(old, new).prefix { $0 == $1 }.count
        guard let position = new[common...].firstIndex(where: \.isNewline) else { return nil }
        new.remove(at: position)
        guard abs(new.count - old.count) <= 8 else { return nil }
        return String(new)
    }
}
