import XCTest

/// „Auftrag in Worten“ von Hand bedient, ohne Roboter: die App im
/// iPhone-Simulator, der rosbridge-Simulator in Raumfahrt
/// (`Tools/mock_rosbridge.py --raumfahrt`) und der echte Auftragsdienst mit
/// fester Regel statt KI. Beide startet
///
///     python3 Tools/mit_auftragsdienst.py --raumfahrt -- xcodebuild test …
///
/// Ohne sie werden die Tests übersprungen. Wohnung und Räume sind erfunden.
/// Wie viele Raumaufträge bei Amadeus ankamen, zählt der Aufruf selbst
/// (`--fahrten`).
final class TextOrderUITests: XCTestCase {
    private var app: XCUIApplication!

    override func setUpWithError() throws {
        continueAfterFailure = false
        let environment = ProcessInfo.processInfo.environment
        guard let bridge = environment["KI_ROSBRIDGE_ADRESSE"],
              let service = environment["KI_AUFTRAGSDIENST_ADRESSE"],
              let code = environment["KI_AUFTRAGSDIENST_CODE"] else {
            throw XCTSkip("Gegenstellen laufen nicht (Tools/mit_auftragsdienst.py --raumfahrt)")
        }
        app = XCUIApplication()
        // Nur für diesen Start; die gespeicherte Adresse bleibt unberührt.
        app.launchArguments = ["-robot_bridge_url", bridge]
        app.launch()
        app.tabBars.buttons["Karte"].tap()
        XCTAssertTrue(app.staticTexts["Raumfahrt"].waitForExistence(timeout: 20), "Raumfahrt-Betrieb")
        try setUpService(address: service, code: code)
    }

    /// Ein Auftrag mit zwei Räumen: Vorschlag, „Fahren“, Ankunft, der nächste
    /// Vorschlag, wieder „Fahren“, „Fertig“.
    func testAnOrderWithTwoRooms() throws {
        ask("Fahr erst ins Bad, dann in die Küche")
        waitForText("KI schlägt vor: „Bad“")
        capture("2 Vorschlag Bad")
        drive()
        waitForText("Amadeus fährt zu „Bad“.")
        capture("3 Fahrt ins Bad")
        waitForText("KI schlägt vor: „Küche“", timeout: 40)
        XCTAssertTrue(app.staticTexts["„Bad“: angekommen"].exists)
        capture("4 Vorschlag Kueche")
        drive()
        waitForText("Fertig", timeout: 40)
        XCTAssertTrue(app.staticTexts["Alle genannten Räume sind erreicht."].exists)
        XCTAssertTrue(app.staticTexts["„Küche“: angekommen"].exists)
        capture("5 Fertig")
        // Das Textfeld ist frei für den nächsten Auftrag.
        XCTAssertFalse(app.buttons["KI fragen"].isEnabled)
    }

    /// Rückfrage der KI, Antwort, dann „Nein“ zum Vorschlag.
    func testAQuestionAndNo() throws {
        ask("Fahr mal los")
        waitForText("In welchen Raum soll Amadeus fahren?")
        capture("6 Rueckfrage")
        type("Ins Bad bitte", into: "auftrag-antwort")
        app.buttons["Antworten"].tap()
        waitForText("KI schlägt vor: „Bad“")
        app.buttons["Nein"].tap()
        waitForText("Auftrag beendet")
        capture("7 Nein")
        // Der Text bleibt zum Ändern stehen, ein neuer Auftrag geht sofort.
        XCTAssertTrue(app.buttons["KI fragen"].isEnabled)
        ask("", clearing: false)
        waitForText("In welchen Raum soll Amadeus fahren?")
        app.buttons["Auftrag beenden"].tap()
        waitForText("Auftrag beendet")
    }

    /// NOT-AUS während der Fahrt: Der Auftrag endet; nach der Freigabe geht
    /// nichts von selbst weiter.
    func testEmergencyStopEndsTheOrder() throws {
        ask("Fahr ins Gästezimmer")
        waitForText("KI schlägt vor: „Gästezimmer“")
        drive()
        waitForText("Amadeus fährt zu „Gästezimmer“.")
        app.buttons["NOT-AUS"].tap()
        waitForText("NOT-AUS – Auftrag beendet")
        capture("8 NOT-AUS")
        let release = app.buttons["NOT-AUS FREIGEBEN"]
        XCTAssertTrue(release.waitForExistence(timeout: 5))
        release.tap()
        app.alerts.buttons["Freigeben"].tap()
        XCTAssertTrue(app.buttons["NOT-AUS"].waitForExistence(timeout: 5))
        Thread.sleep(forTimeInterval: 2)
        XCTAssertTrue(app.staticTexts["NOT-AUS – Auftrag beendet"].exists)
        XCTAssertFalse(app.staticTexts["Amadeus fährt zu „Gästezimmer“."].exists)
    }

    /// Reiter gewechselt: Der Auftrag endet und sagt beim Zurückkommen, warum.
    func testLeavingTheTabEndsTheOrder() throws {
        ask("Fahr in die Küche")
        waitForText("KI schlägt vor: „Küche“")
        app.tabBars.buttons["Steuerung"].tap()
        app.tabBars.buttons["Karte"].tap()
        waitForText("Der Reiter „Karte“ war nicht mehr offen.")
        XCTAssertFalse(app.buttons["auftrag-fahren"].exists)
        capture("9 Reiter verlassen")
    }

    // MARK: Handgriffe

    /// Trägt Adresse und Kopplungscode ein und prüft die Verbindung.
    private func setUpService(address: String, code: String) throws {
        let row = app.buttons["auftrag-einrichten"]
        scroll(to: row)
        row.tap()
        let addressField = app.textFields["Adresse"]
        XCTAssertTrue(addressField.waitForExistence(timeout: 5))
        replaceText(of: addressField, with: address)
        replaceText(of: app.textFields["Kopplungscode"], with: code)
        app.buttons["Speichern und prüfen"].tap()
        waitForText("KI bereit (regel)")
        capture("1 KI-Rechner einrichten")
        app.buttons["Fertig"].tap()
        XCTAssertTrue(app.staticTexts["Auftrag in Worten"].firstMatch.waitForExistence(timeout: 5))
    }

    private func ask(_ text: String, clearing: Bool = true) {
        if clearing {
            type(text, into: "auftrag-text")
        }
        let button = app.buttons["KI fragen"]
        scroll(to: button)
        button.tap()
    }

    /// „Fahren“ ist in der ersten Sekunde gesperrt.
    private func drive() {
        let button = app.buttons["auftrag-fahren"]
        XCTAssertTrue(button.waitForExistence(timeout: 5))
        let enabled = expectation(for: NSPredicate(format: "isEnabled == true"), evaluatedWith: button)
        wait(for: [enabled], timeout: 10)
        scroll(to: button)
        button.tap()
    }

    private func type(_ text: String, into identifier: String) {
        let field = app.descendants(matching: .any)[identifier].firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        scroll(to: field)
        replaceText(of: field, with: text)
    }

    private func replaceText(of field: XCUIElement, with text: String) {
        field.tap()
        if let value = field.value as? String, !value.isEmpty, value != field.placeholderValue {
            field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: value.count + 2))
        }
        field.typeText(text)
    }

    /// Schiebt die Liste, bis das Element zwischen Titel und NOT-AUS liegt.
    private func scroll(to element: XCUIElement) {
        for _ in 0..<12 {
            if element.exists, element.isHittable { return }
            app.swipeUp(velocity: .slow)
        }
        for _ in 0..<12 {
            if element.exists, element.isHittable { return }
            app.swipeDown(velocity: .slow)
        }
        XCTAssertTrue(element.exists && element.isHittable, "Nicht erreichbar: \(element)")
    }

    private func waitForText(_ text: String, timeout: TimeInterval = 15) {
        let element = app.staticTexts[text].firstMatch
        XCTAssertTrue(element.waitForExistence(timeout: timeout), "Text fehlt: \(text)")
    }

    private func capture(_ name: String) {
        // Einmal zur Ruhe kommen lassen (Scrollen, Tastatur).
        Thread.sleep(forTimeInterval: 0.6)
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
