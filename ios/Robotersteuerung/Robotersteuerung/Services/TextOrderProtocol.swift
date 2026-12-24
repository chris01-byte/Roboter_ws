import Foundation

/// JSON zwischen App und Auftragsdienst (`ki_auftraege/auftrag/vertrag.py`,
/// `ki_auftraege/auftragsdienst.py`). Gelesen wird streng: Eine Antwort ist
/// ganz verstanden, oder sie ist unbrauchbar. Eine unbekannte `art` ist
/// unbrauchbar, nie ein Fahrvorschlag.
enum TextOrderProtocol {
    static let decisionPath = "/v1/entscheidung"
    static let statusPath = "/v1/zustand"
    static let pairingCodeHeader = "X-Kopplungscode"
    static let serviceName = "ki_auftraege"
    /// `quelle` einer Antwort, die nicht vom Modell kommt, weil es versagt hat.
    static let fallbackSource = "rueckfall"

    // MARK: Anfrage

    /// Körper von `POST /v1/entscheidung`.
    static func requestBody(for request: TextOrderRequest) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        let body = try encoder.encode(RequestBody(request))
        guard body.count <= TextOrderLimits.maximumRequestBytes else {
            throw TextOrderServiceProblem.requestRefused("Sie ist zu groß.")
        }
        return body
    }

    // MARK: Antworten

    /// Antwort auf `POST /v1/entscheidung` (Status 200).
    static func decision(from body: Data) throws -> TextOrderDecision {
        let answer: DecisionBody
        do {
            answer = try JSONDecoder().decode(DecisionBody.self, from: body)
        } catch {
            throw TextOrderServiceProblem.unusableAnswer("Sie passt nicht zum Vertrag.")
        }
        guard answer.schemaVersion == TextOrderLimits.schemaVersion else {
            throw TextOrderServiceProblem.unusableAnswer("App und Dienst haben verschiedene Stände.")
        }
        let text = TextOrderText.clean(answer.text, maximumLength: TextOrderLimits.maximumTextLength)
        guard answer.source != fallbackSource else {
            // Der Dienst antwortet dann „geht_nicht“, aber nicht, weil die KI
            // den Auftrag geprüft hätte: Ihr Modell fehlt, ist zu langsam oder
            // antwortet Unsinn.
            throw TextOrderServiceProblem.noProposal(text)
        }
        let action: TextOrderDecision.Action
        switch answer.kind {
        case "fahre":
            guard let roomID = answer.roomID, !roomID.isEmpty else {
                throw TextOrderServiceProblem.unusableAnswer("Im Vorschlag fehlt der Raum.")
            }
            action = .drive(roomID: roomID, reason: text)
        case "frage":
            guard !text.isEmpty else {
                throw TextOrderServiceProblem.unusableAnswer("Die Rückfrage ist leer.")
            }
            action = .question(text)
        case "fertig":
            action = .finished(text)
        case "geht_nicht":
            action = .impossible(text)
        default:
            throw TextOrderServiceProblem.unusableAnswer("Die App kennt diese Art von Schritt nicht.")
        }
        return TextOrderDecision(orderID: answer.orderID, step: answer.step, action: action)
    }

    /// Antwort auf `GET /v1/zustand` (Status 200).
    static func serviceStatus(from body: Data) throws -> TextOrderServiceStatus {
        guard let status = try? JSONDecoder().decode(StatusBody.self, from: body),
              status.service == serviceName,
              status.schemaVersion == TextOrderLimits.schemaVersion else {
            throw TextOrderServiceProblem.notTheService
        }
        return TextOrderServiceStatus(
            isReady: status.isReady,
            modelName: TextOrderText.clean(status.model?.name ?? "", maximumLength: 80)
        )
    }

    /// Problem zu einem HTTP-Status ungleich 200.
    static func problem(status: Int, body: Data) -> TextOrderServiceProblem {
        switch status {
        case 401:
            return .wrongCode
        case 429:
            return .tooManyRequests
        case 503:
            return .busy
        case 400, 411, 413:
            let refusal = try? JSONDecoder().decode(RefusalBody.self, from: body)
            let place = [refusal?.field, refusal?.reason].compactMap { $0 }.joined(separator: ": ")
            return .requestRefused(TextOrderText.clean(place, maximumLength: 120))
        default:
            return .notTheService
        }
    }
}

/// Zustand des Dienstes (`GET /v1/zustand`), soweit die App ihn braucht.
struct TextOrderServiceStatus: Equatable, Sendable {
    /// Das Modell ist da und kann antworten.
    let isReady: Bool
    let modelName: String
}

// MARK: - Form der Nachrichten

private struct RequestBody: Encodable {
    let schemaVersion: Int
    let orderID: String
    let step: Int
    let text: String
    let rooms: [TextOrderRoom]
    let location: Location
    let history: [HistoryEntry]

    init(_ request: TextOrderRequest) {
        schemaVersion = TextOrderLimits.schemaVersion
        orderID = request.orderID
        step = request.step
        text = request.text
        rooms = request.rooms
        location = Location(location: request.location)
        history = request.history.map(HistoryEntry.init)
    }

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case orderID = "auftrag_id"
        case step = "schritt"
        case text = "auftrag"
        case rooms = "raeume"
        case location = "standort"
        case history = "verlauf"
    }

    struct Location: Encodable {
        let location: TextOrderLocation

        enum CodingKeys: String, CodingKey {
            case roomID = "raum_id"
            case isConfirmed = "bestaetigt"
        }

        func encode(to encoder: Encoder) throws {
            var container = encoder.container(keyedBy: CodingKeys.self)
            // Unbekannt steht ausdrücklich als `null` da.
            try container.encode(location.roomID, forKey: .roomID)
            try container.encode(location.isConfirmed, forKey: .isConfirmed)
        }
    }

    struct HistoryEntry: Encodable {
        let entry: TextOrderHistoryEntry

        init(_ entry: TextOrderHistoryEntry) {
            self.entry = entry
        }

        enum CodingKeys: String, CodingKey {
            case step = "schritt"
            case kind = "art"
            case roomID = "raum_id"
            case result = "ergebnis"
            case message = "meldung"
            case question = "frage"
            case answer = "antwort"
        }

        func encode(to encoder: Encoder) throws {
            var container = encoder.container(keyedBy: CodingKeys.self)
            switch entry {
            case let .drive(step, roomID, result, message):
                try container.encode(step, forKey: .step)
                try container.encode("fahre", forKey: .kind)
                try container.encode(roomID, forKey: .roomID)
                try container.encode(result, forKey: .result)
                try container.encode(message, forKey: .message)
            case let .question(step, question, answer):
                try container.encode(step, forKey: .step)
                try container.encode("frage", forKey: .kind)
                try container.encode(question, forKey: .question)
                try container.encode(answer, forKey: .answer)
            }
        }
    }
}

private struct DecisionBody: Decodable {
    let schemaVersion: Int
    let orderID: String
    let step: Int
    let kind: String
    let text: String
    let roomID: String?
    let source: String?

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case orderID = "auftrag_id"
        case step = "schritt"
        case kind = "art"
        case text
        case roomID = "raum_id"
        case source = "quelle"
    }
}

private struct StatusBody: Decodable {
    struct Model: Decodable {
        let name: String?
    }

    let schemaVersion: Int
    let service: String
    let isReady: Bool
    let model: Model?

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case service = "dienst"
        case isReady = "bereit"
        case model = "modell"
    }
}

private struct RefusalBody: Decodable {
    let field: String?
    let reason: String?

    enum CodingKeys: String, CodingKey {
        case field = "feld"
        case reason = "grund"
    }
}
