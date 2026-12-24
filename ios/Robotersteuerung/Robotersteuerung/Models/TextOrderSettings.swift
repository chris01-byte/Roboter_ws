import Foundation

/// Wo der Auftragsdienst läuft und womit sich die App dort ausweist. Ohne
/// diese Angaben gibt es keinen Auftrag in Worten; alles andere in der App
/// arbeitet unverändert (Rückfall: Eintrag löschen).
struct TextOrderEndpoint: Equatable, Sendable {
    /// `http://<Adresse>:<Port>`, geprüft durch `TextOrderServiceAddress`.
    let address: String
    /// `ABCD-EFGH-JKMN`, geprüft durch `TextOrderPairingCode`. Liegt nur im
    /// Schlüsselbund, nie im Protokoll und nie in einer Meldung.
    let pairingCode: String
}

/// Prüft die eingetippte Adresse des KI-Rechners. Der Dienst spricht HTTP
/// ohne Verschlüsselung. Deshalb gelten nur Adressen im Haus: private
/// IPv4-Adressen, Namen mit „.local“ und Namen ohne Punkt. Ein Tippfehler
/// schickt so weder Auftrag noch Kopplungscode ins Internet. Andere Namen
/// (z. B. „rechner.fritz.box“) ließe auch iOS nicht unverschlüsselt zu
/// (`NSAllowsLocalNetworking` in der Info.plist).
enum TextOrderServiceAddress {
    /// Vorgabe des Dienstes (`STANDARD_PORT` in `auftragsdienst.py`).
    static let defaultPort = 8765

    enum Problem: Error, Equatable, Sendable {
        case empty
        case unreadable
        case notInHouse

        var message: String {
            switch self {
            case .empty:
                return "Bitte die Adresse des KI-Rechners eintragen."
            case .unreadable:
                return "Diese Adresse ist nicht lesbar. Beispiel: 192.168.178.40"
            case .notInHouse:
                return "Nur Adressen im Haus: eine IP-Adresse wie 192.168.178.40 "
                    + "oder ein Name mit „.local“."
            }
        }
    }

    /// „192.168.178.40“, „ki-rechner.local“ oder „http://…:8765/“ →
    /// `http://<Adresse>:<Port>`.
    static func normalized(_ input: String) -> Result<String, Problem> {
        let trimmed = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return .failure(.empty) }
        // Nur sichtbares ASCII. Sonst hinge es von der iOS-Version ab, was
        // `URLComponents` aus Leerzeichen oder Umlauten macht.
        guard trimmed.utf8.allSatisfy({ (33...126).contains($0) }) else {
            return .failure(.unreadable)
        }
        let text = trimmed.contains("://") ? trimmed : "http://" + trimmed
        guard let components = URLComponents(string: text),
              components.scheme?.lowercased() == "http",
              components.user == nil, components.password == nil,
              components.query == nil, components.fragment == nil,
              components.path.isEmpty || components.path == "/",
              let host = components.host?.lowercased(), isPlausible(host: host) else {
            return .failure(.unreadable)
        }
        let port = components.port ?? defaultPort
        guard (1...65_535).contains(port) else { return .failure(.unreadable) }
        guard let inHouse = inHouse(host: host) else { return .failure(.notInHouse) }
        return .success("http://\(inHouse):\(port)")
    }

    /// Für die Anzeige: ohne „http://“ und ohne den üblichen Port.
    static func short(_ address: String) -> String {
        var text = Substring(address)
        if text.hasPrefix("http://") {
            text = text.dropFirst("http://".count)
        }
        if text.hasSuffix(":\(defaultPort)") {
            text = text.dropLast(":\(defaultPort)".count)
        }
        return String(text)
    }

    private static func isPlausible(host: String) -> Bool {
        guard !host.isEmpty, host.utf8.count <= 253 else { return false }
        return host.split(separator: ".", omittingEmptySubsequences: false).allSatisfy { label in
            !label.isEmpty && label.utf8.count <= 63 && label.utf8.allSatisfy { byte in
                (97...122).contains(byte) || (48...57).contains(byte) || byte == 45 || byte == 95
            }
        }
    }

    /// Die Adresse, wenn sie im Haus liegt; sonst `nil`.
    private static func inHouse(host: String) -> String? {
        let labels = host.split(separator: ".")
        // Nur Ziffern und Punkte: Das ist als IPv4-Adresse gemeint. Sie wird
        // aus den gelesenen Zahlen neu geschrieben: „010.0.0.7“ läse das
        // System sonst mit der führenden Null als 8.0.0.7.
        if labels.allSatisfy({ $0.allSatisfy(\.isNumber) }) {
            let octets = labels.compactMap { UInt8($0) }
            guard labels.count == 4, octets.count == 4 else { return nil }
            switch (octets[0], octets[1]) {
            case (10, _), (127, _), (192, 168), (169, 254), (172, 16...31):
                return octets.map(String.init).joined(separator: ".")
            default:
                return nil
            }
        }
        // Auch „0x08080808“ läse das System als Zahl, nicht als Namen.
        guard let last = labels.last, !last.hasPrefix("0x") else { return nil }
        return labels.count == 1 || last == "local" ? host : nil
    }
}

/// Kopplungscode, wie ihn der Dienst beim Start anzeigt.
enum TextOrderPairingCode {
    /// `CODE_ZEICHEN` und `CODE_LAENGE` in `auftragsdienst.py`: ohne leicht
    /// verwechselbare Zeichen (0/O, 1/I/L).
    static let alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    static let length = 12

    static let formatHint =
        "Der Code hat 12 Zeichen, zum Beispiel ABCD-EFGH-JKMN. 0, O, 1, I und L kommen nicht vor."

    /// „abcd efgh jkmn“ → „ABCD-EFGH-JKMN“; `nil`: So sieht kein Code aus.
    static func normalized(_ input: String) -> String? {
        let characters = input.uppercased().filter { character in
            !character.isWhitespace && !"-‐‑‒–—−".contains(character)
        }
        guard characters.count == length, characters.allSatisfy(alphabet.contains) else {
            return nil
        }
        let groups = stride(from: 0, to: length, by: 4).map { start -> Substring in
            let from = characters.index(characters.startIndex, offsetBy: start)
            return characters[from..<characters.index(from, offsetBy: 4)]
        }
        return groups.joined(separator: "-")
    }
}

/// Was die App über den Auftragsdienst weiß, für die Anzeige.
enum TextOrderServiceState: Equatable, Sendable {
    /// Keine Adresse eingestellt.
    case notConfigured
    /// Eingestellt, noch nicht gefragt.
    case unknown
    case checking
    case ready(modelName: String)
    case problem(TextOrderServiceProblem)
}
