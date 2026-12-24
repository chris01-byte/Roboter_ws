import Foundation

/// Was die Karte „Auftrag in Worten“ zeigt. Alle Texte und die Frage, welcher
/// Knopf wann bedienbar ist, stehen hier und sind ohne Oberfläche prüfbar;
/// die Ansicht zeichnet nur.
struct TextOrderCardContent: Equatable, Sendable {
    enum Tone: Equatable, Sendable {
        case neutral
        case success
        case warning
        case danger
    }

    enum Stage: Equatable, Sendable {
        /// Textfeld und „KI fragen“; `blockedReason`: warum gerade nicht.
        case input(blockedReason: String?)
        case asking(since: Date)
        case proposal(Proposal)
        case question(String)
        /// „Fahren“ gesendet, Bestätigung steht aus.
        case driveRequested(String)
        case driving(String)
    }

    struct Proposal: Equatable, Sendable {
        /// „KI schlägt vor: „Bad““
        let title: String
        /// Grund der KI; leer, wenn sie keinen nennt.
        let reason: String
        /// Warum „Fahren“ gerade gesperrt ist (dieselbe Prüfung wie bei
        /// „Hinfahren“); `nil`: frei.
        let blockedReason: String?
        /// Warum das letzte „Fahren“ nichts gesendet hat.
        let problem: String?
    }

    struct LogLine: Equatable, Sendable, Identifiable {
        let id: Int
        let text: String
        let tone: Tone
    }

    struct Ending: Equatable, Sendable {
        let title: String
        let detail: String
        let tone: Tone
    }

    /// Knopf „Auftrag beenden“.
    struct EndButton: Equatable, Sendable {
        let title: String
        let isEnabled: Bool
    }

    let stage: Stage
    /// Text des laufenden oder letzten Auftrags.
    let orderText: String?
    let log: [LogLine]
    let ending: Ending?
    let endButton: EndButton?

    /// Steht immer unter der Karte.
    static let footnote = "Die KI schlägt nur vor. Gefahren wird erst nach „Fahren“."
    static let proposalNote = "Amadeus fährt allein zum Fahrziel. NOT-AUS bereithalten."

    /// `roomBlockingReason`: Sperre für den vorgeschlagenen Raum
    /// (`textOrderBlockingReason(roomID:)`), nur beim Vorschlag nötig.
    init(flow: TextOrderFlow, situation: TextOrderSituation, roomBlockingReason: String?) {
        orderText = flow.text.isEmpty ? nil : flow.text
        log = flow.steps.compactMap { Self.logLine(for: $0, orderIsActive: flow.isActive) }
        switch flow.phase {
        case .idle:
            stage = .input(blockedReason: TextOrderPolicy.startBlockingReason(situation))
            ending = nil
            endButton = nil
        case let .ended(reason):
            stage = .input(blockedReason: TextOrderPolicy.startBlockingReason(situation))
            ending = reason.ending
            endButton = nil
        case let .asking(since):
            stage = .asking(since: since)
            ending = nil
            endButton = EndButton(title: "Auftrag beenden", isEnabled: true)
        case let .proposal(proposal):
            stage = .proposal(Proposal(
                title: "KI schlägt vor: „\(proposal.roomName)“",
                reason: proposal.reason,
                blockedReason: roomBlockingReason,
                problem: proposal.problem
            ))
            ending = nil
            // „Nein“ beendet den Auftrag schon; ein zweiter Knopf mit
            // derselben Wirkung verwirrte nur.
            endButton = nil
        case let .question(question):
            stage = .question(question)
            ending = nil
            endButton = EndButton(title: "Auftrag beenden", isEnabled: true)
        case let .driveRequested(drive):
            stage = .driveRequested(
                "Fahrt zu „\(drive.roomName)“ gesendet – warte auf Bestätigung …"
            )
            ending = nil
            endButton = EndButton(title: "Auftrag beenden", isEnabled: false)
        case let .driving(drive):
            stage = .driving(
                drive.cancelRequested
                    ? "Abbruch gesendet. Der Auftrag endet mit dieser Fahrt."
                    : "Amadeus fährt zu „\(drive.roomName)“."
            )
            ending = nil
            endButton = EndButton(
                title: drive.cancelRequested ? "Auftrag beenden" : "Anhalten und Auftrag beenden",
                isEnabled: true
            )
        }
    }

    /// Protokollzeile eines Schritts; `nil`, solange der Schritt noch als
    /// Vorschlag, Frage oder Fahrt groß in der Karte steht.
    private static func logLine(for step: TextOrderFlow.Step, orderIsActive: Bool) -> LogLine? {
        switch step.content {
        case let .drive(_, roomName, _, result, message):
            switch result {
            case .arrived:
                return LogLine(id: step.number, text: "„\(roomName)“: angekommen", tone: .success)
            case .failed:
                return LogLine(
                    id: step.number,
                    text: "„\(roomName)“: gescheitert" + (message.isEmpty ? "" : " – \(message)"),
                    tone: .danger
                )
            case .stopped:
                return LogLine(id: step.number, text: "„\(roomName)“: abgebrochen", tone: .warning)
            case .declined:
                return LogLine(id: step.number, text: "„\(roomName)“: Nein", tone: .neutral)
            case .none:
                return orderIsActive
                    ? nil
                    : LogLine(id: step.number, text: "„\(roomName)“: ohne Ergebnis", tone: .neutral)
            }
        case let .question(text, answer):
            guard let answer else {
                return orderIsActive
                    ? nil
                    : LogLine(id: step.number, text: "\(text) – ohne Antwort", tone: .neutral)
            }
            return LogLine(id: step.number, text: "\(text) – „\(answer)“", tone: .neutral)
        }
    }
}

// MARK: - Texte

extension TextOrderEnd {
    var ending: TextOrderCardContent.Ending {
        switch self {
        case let .finished(text):
            return .init(title: "Fertig", detail: text, tone: .success)
        case let .impossible(text):
            return .init(title: "Geht nicht", detail: text, tone: .warning)
        case .declined:
            return .init(title: "Auftrag beendet", detail: "Du hast „Nein“ getippt.", tone: .neutral)
        case .byUser(stopsDrive: false):
            return .init(title: "Auftrag beendet", detail: "", tone: .neutral)
        case .byUser(stopsDrive: true):
            return .init(
                title: "Auftrag beendet",
                detail: "Abbruch der Fahrt gesendet. Ob Amadeus steht, zeigt die Leiste unter der Karte.",
                tone: .warning
            )
        case .emergencyStop:
            return .init(
                title: "NOT-AUS – Auftrag beendet",
                detail: "Nach der Freigabe geht nichts von selbst weiter.",
                tone: .danger
            )
        case let .connectionLost(whileDriving):
            return .init(
                title: "Verbindung zu Amadeus unterbrochen",
                detail: "Der Auftrag ist beendet." + Self.drivingNote(whileDriving),
                tone: .danger
            )
        case let .leftTab(whileDriving):
            return .init(
                title: "Auftrag beendet",
                detail: "Der Reiter „Karte“ war nicht mehr offen." + Self.drivingNote(whileDriving),
                tone: .warning
            )
        case .otherDrive:
            return .init(
                title: "Auftrag beendet",
                detail: "Eine andere Fahrt hat begonnen.",
                tone: .warning
            )
        case .noReply:
            return .init(
                title: "Auftrag beendet",
                detail: "Fünf Minuten lang kam keine Antwort von dir.",
                tone: .warning
            )
        case let .service(problem):
            return .init(
                title: problem.label,
                detail: "\(problem.message) Der Auftrag ist beendet; „Hinfahren“ geht wie immer.",
                tone: .danger
            )
        case .stepLimit:
            return .init(
                title: "Auftrag beendet",
                detail: "Mehr als \(TextOrderLimits.maximumSteps) Schritte macht ein Auftrag nicht. "
                    + "Gib den Rest als neuen Auftrag ein.",
                tone: .warning
            )
        case let .failedTwice(roomName):
            return .init(
                title: "Auftrag beendet",
                detail: "Die Fahrt zu „\(roomName)“ ist zweimal gescheitert.",
                tone: .danger
            )
        case let .driveStopped(message):
            return .init(
                title: "Fahrt abgebrochen – Auftrag beendet",
                detail: message,
                tone: .warning
            )
        case let .driveRefused(reason):
            return .init(
                title: "Amadeus nimmt die Fahrt nicht an",
                detail: "\(reason) Der Auftrag ist beendet.",
                tone: .danger
            )
        case .driveUnconfirmed:
            return .init(
                title: "Keine Bestätigung von Amadeus",
                detail: "Der Auftrag ist beendet, nichts wird wiederholt. "
                    + "Ob Amadeus fährt, zeigt die Leiste unter der Karte.",
                tone: .danger
            )
        case .driveEndUnknown:
            return .init(
                title: "Ende der Fahrt unbekannt",
                detail: "Amadeus meldet die Fahrt nicht mehr, aber auch kein Ergebnis. "
                    + "Der Auftrag ist beendet.",
                tone: .danger
            )
        case .noRooms:
            return .init(
                title: "Auftrag beendet",
                detail: TextOrderPolicy.noRoomsReason,
                tone: .warning
            )
        }
    }

    private static func drivingNote(_ whileDriving: Bool) -> String {
        whileDriving ? " Eine laufende Fahrt geht zu Ende." : ""
    }
}

extension TextOrderServiceProblem {
    /// Kurz, für den Zustand oben rechts in der Karte.
    var label: String {
        switch self {
        case .notConfigured:
            return "KI nicht eingerichtet"
        case .unreachable:
            return "KI nicht erreichbar"
        case .timedOut:
            return "KI zu langsam"
        case .wrongCode:
            return "Code stimmt nicht"
        case .busy, .tooManyRequests:
            return "KI beschäftigt"
        case .modelNotReady:
            return "KI nicht bereit"
        case .notTheService:
            return "Kein Auftragsdienst"
        case .blockedBySystem:
            return "Adresse nicht erlaubt"
        case .requestRefused, .unusableAnswer:
            return "KI versteht nicht"
        }
    }

    /// Was los ist und was hilft.
    var message: String {
        switch self {
        case .notConfigured:
            return "Trage Adresse und Kopplungscode des KI-Rechners ein."
        case .unreachable:
            return "Ist der KI-Rechner an, läuft der Auftragsdienst, und ist das iPhone im selben WLAN?"
        case .timedOut:
            return "Die Antwort kam nicht rechtzeitig."
        case .wrongCode:
            return "Der Kopplungscode passt nicht zu dem, den der Auftragsdienst beim Start anzeigt."
        case .busy:
            return "Die KI arbeitet noch an einer anderen Frage. Kurz warten, dann neu fragen."
        case .tooManyRequests:
            return "Zu viele Fragen in einer Minute. Kurz warten, dann neu fragen."
        case let .modelNotReady(name):
            return name.isEmpty
                ? "Der Auftragsdienst läuft, aber sein Modell ist nicht bereit."
                : "Der Auftragsdienst läuft, aber das Modell „\(name)“ ist nicht bereit."
        case .notTheService:
            return "Unter dieser Adresse antwortet etwas anderes. Stimmen Adresse und Port?"
        case .blockedBySystem:
            return "iOS lässt diese Adresse nicht zu. Nimm die IP-Adresse des KI-Rechners."
        case let .requestRefused(reason):
            return "Der Auftragsdienst nimmt die Anfrage nicht an."
                + (reason.isEmpty ? "" : " (\(reason))")
        case let .unusableAnswer(reason):
            return "Die Antwort ist unbrauchbar: \(reason)"
        }
    }
}

extension TextOrderServiceState {
    /// Anzeige oben rechts in der Karte.
    var label: String {
        switch self {
        case .notConfigured:
            return "KI nicht eingerichtet"
        case .unknown, .checking:
            return "KI wird gefragt …"
        case .ready:
            return "KI bereit"
        case let .problem(problem):
            return problem.label
        }
    }

    var tone: TextOrderCardContent.Tone {
        switch self {
        case .notConfigured, .unknown, .checking:
            return .neutral
        case .ready:
            return .success
        case .problem:
            return .danger
        }
    }
}
