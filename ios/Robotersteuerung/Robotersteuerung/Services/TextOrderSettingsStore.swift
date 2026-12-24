import Foundation
import Security

/// Wo die App Adresse und Kopplungscode des Auftragsdienstes ablegt. Die
/// Vorgabe ist `live`; nur Tests ersetzen sie.
struct TextOrderSettingsStore {
    var load: @MainActor () -> TextOrderEndpoint?
    /// `nil`: gespeichert; sonst der Grund für die Anzeige.
    var save: @MainActor (TextOrderEndpoint) -> String?
    var remove: @MainActor () -> Void
}

extension TextOrderSettingsStore {
    private static let addressKey = "text_order_service_address"

    /// Adresse in den Einstellungen der App (wie `robot_bridge_url`), der
    /// Kopplungscode nur im Schlüsselbund dieses Geräts.
    static let live = TextOrderSettingsStore(
        load: {
            guard let stored = UserDefaults.standard.string(forKey: addressKey),
                  case let .success(address) = TextOrderServiceAddress.normalized(stored),
                  let code = PairingCodeKeychain.read().flatMap(TextOrderPairingCode.normalized) else {
                return nil
            }
            return TextOrderEndpoint(address: address, pairingCode: code)
        },
        save: { endpoint in
            let status = PairingCodeKeychain.write(endpoint.pairingCode)
            guard status == errSecSuccess else {
                return "Der Kopplungscode ließ sich nicht im Schlüsselbund speichern (Fehler \(status))."
            }
            UserDefaults.standard.set(endpoint.address, forKey: addressKey)
            return nil
        },
        remove: {
            UserDefaults.standard.removeObject(forKey: addressKey)
            PairingCodeKeychain.delete()
        }
    )
}

/// Kopplungscode im Schlüsselbund: nur bei entsperrtem Gerät lesbar, nicht in
/// Sicherungen auf andere Geräte übertragbar.
private enum PairingCodeKeychain {
    private static var item: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: "ki-auftragsdienst",
            kSecAttrAccount as String: "kopplungscode"
        ]
    }

    static func read() -> String? {
        var query = item
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess,
              let data = result as? Data else {
            return nil
        }
        return String(data: data, encoding: .utf8)
    }

    static func write(_ code: String) -> OSStatus {
        let value = Data(code.utf8)
        let updated = SecItemUpdate(
            item as CFDictionary,
            [kSecValueData as String: value] as CFDictionary
        )
        guard updated == errSecItemNotFound else { return updated }
        var new = item
        new[kSecValueData as String] = value
        new[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        return SecItemAdd(new as CFDictionary, nil)
    }

    static func delete() {
        SecItemDelete(item as CFDictionary)
    }
}
