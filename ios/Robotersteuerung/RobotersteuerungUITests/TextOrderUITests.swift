import XCTest

/// „Auftrag in Worten“ von Hand bedient, ohne Roboter: die App im
/// iPhone-Simulator, der rosbridge-Simulator in Raumfahrt
/// (`Tools/mock_rosbridge.py --raumfahrt`) und der echte Auftragsdienst mit
/// fester Regel statt KI. Beide startet
///
///     python3 Tools/mit_auftragsdienst.py --raumfahrt --tempo 0.25 -- xcodebuild test …
///
/// Ohne sie werden die Tests übersprungen. Wohnung und Räume sind erfunden.
/// Mit dem langsamen Tempo dauert eine Fahrt über 15 s, damit der Test sie
/// sicher sieht. Wie viele Raumaufträge bei Amadeus
/// ankamen, zählt der Aufruf selbst (`--fahrten`). Jeder Test nimmt eigene
/// Räume, denn Amadeus bleibt stehen, wo ihn der Test davor gelassen hat.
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
        // Nur für diesen Start: die gespeicherte Adresse bleibt unberührt,
        // Uhrzeiten wie auf einem deutschen iPhone.
        app.launchArguments = [
            "-robot_bridge_url", bridge, "-AppleLanguages", "(de)", "-AppleLocale", "de_DE"
        ]
        app.launch()
        app.tabBars.buttons["Karte"].tap()
        waitForText("Raumfahrt", timeout: 60)
        // Die Einstellung bleibt von Test zu Test erhalten.
        if !text("KI bereit").waitForExistence(timeout: 10) {
            setUpService(address: service, code: code)
        }
    }

    /// Ein Auftrag mit zwei Räumen: Vorschlag, „Fahren“, Ankunft, der nächste
    /// Vorschlag, wieder „Fahren“, „Fertig“.
    func testAnOrderWithTwoRooms() throws {
        ask("Fahr erst ins Bad, dann in die Küche", until: "KI schlägt vor: „Bad“")
        capture("2 Vorschlag Bad")
        drive(to: "Bad")
        capture("3 Fahrt ins Bad")
        waitForText("KI schlägt vor: „Küche“", timeout: 90)
        XCTAssertTrue(text("„Bad“: angekommen").exists)
        capture("4 Vorschlag Kueche")
        drive(to: "Küche")
        waitForText("Alle genannten Räume sind erreicht.", timeout: 90)
        XCTAssertTrue(text("„Küche“: angekommen").exists)
        capture("5 Fertig")
        // Das Textfeld ist frei für den nächsten Auftrag.
        XCTAssertFalse(app.buttons["KI fragen"].isEnabled)
    }

    /// Rückfrage der KI, Antwort, dann „Nein“ zum Vorschlag.
    func testAQuestionAndNo() throws {
        // „Senden“ auf der Tastatur wirkt wie der Knopf. Erst tippen, dann
        // senden: In einem Rutsch hält die App es für eingefügten Text.
        let field = type("Fahr mal los", into: "auftrag-text")
        field.typeText("\n")
        waitForText("In welchen Raum soll Amadeus fahren?")
        capture("6 Rueckfrage")
        type("Ins Wohnzimmer bitte", into: "auftrag-antwort")
        let reply = app.buttons["Antworten"]
        waitUntilClearWhileTyping(reply)
        press(reply, until: "KI schlägt vor: „Wohnzimmer“")
        press(app.buttons["Nein"], until: "Du hast „Nein“ getippt.")
        capture("7 Nein")
        // Der Text bleibt zum Ändern stehen, ein neuer Auftrag geht sofort.
        ask(nil, until: "In welchen Raum soll Amadeus fahren?")
        press(app.buttons["Auftrag beenden"], until: "Auftrag beendet")
        XCTAssertFalse(app.buttons["Antworten"].exists)
    }

    /// NOT-AUS während der Fahrt: Der Auftrag endet; nach der Freigabe geht
    /// nichts von selbst weiter.
    func testEmergencyStopEndsTheOrder() throws {
        ask("Fahr ins Gästezimmer", until: "KI schlägt vor: „Gästezimmer“")
        drive(to: "Gästezimmer")
        button("NOT-AUS").tap()
        waitForText("NOT-AUS – Auftrag beendet")
        capture("8 NOT-AUS")
        let release = button("NOT-AUS FREIGEBEN")
        XCTAssertTrue(release.waitForExistence(timeout: 15))
        release.tap()
        let confirm = app.alerts.buttons["Freigeben"]
        XCTAssertTrue(confirm.waitForExistence(timeout: 15))
        confirm.tap()
        waitForText("Sicherheitsstatus frei")
        Thread.sleep(forTimeInterval: 2)
        XCTAssertTrue(text("NOT-AUS – Auftrag beendet").exists)
        XCTAssertFalse(text("Amadeus fährt zu „Gästezimmer“.").exists)
    }

    /// Reiter gewechselt oder App im Hintergrund: Der Auftrag endet und sagt
    /// beim Zurückkommen, warum.
    func testLeavingTheTabOrTheAppEndsTheOrder() throws {
        ask("Fahr ins Arbeitszimmer", until: "KI schlägt vor: „Arbeitszimmer“")
        app.tabBars.buttons["Steuerung"].tap()
        app.tabBars.buttons["Karte"].tap()
        waitForText("Du hast den Reiter „Karte“ verlassen.")
        scroll(to: text("Du hast den Reiter „Karte“ verlassen."))
        XCTAssertFalse(app.buttons["auftrag-fahren"].exists)
        capture("9 Reiter verlassen")

        // Erst wenn Amadeus wieder verbunden ist, geht ein neuer Auftrag.
        waitUntilEnabled(app.buttons["KI fragen"])
        ask(nil, until: "KI schlägt vor: „Arbeitszimmer“")
        XCUIDevice.shared.press(.home)
        Thread.sleep(forTimeInterval: 1)
        app.activate()
        waitForText("Die App war nicht mehr vorn.")
        scroll(to: text("Die App war nicht mehr vorn."))
        XCTAssertFalse(app.buttons["auftrag-fahren"].exists)
        capture("10 App im Hintergrund")
    }

    // MARK: Handgriffe

    /// Trägt Adresse und Kopplungscode ein und prüft die Verbindung.
    private func setUpService(address: String, code: String) {
        let row = app.buttons["auftrag-einrichten"]
        let addressField = app.textFields["Adresse"]
        for _ in 0..<4 {
            scroll(to: row)
            row.tap()
            if addressField.waitForExistence(timeout: 12) { break }
        }
        // Die Eingabetaste schließt die Tastatur, sonst verdeckt sie den Knopf.
        replaceText(of: addressField, with: address + "\n")
        replaceText(of: app.textFields["Kopplungscode"], with: code + "\n")
        app.buttons["Speichern und prüfen"].tap()
        waitForText("KI bereit (regel)")
        capture("1 KI-Rechner einrichten")
        app.buttons["Schließen"].tap()
        waitForText("Auftrag in Worten")
    }

    /// Auftrag eintippen (`nil`: den Text nehmen, der noch dasteht), „KI
    /// fragen“ und auf die Antwort warten.
    private func ask(_ text: String?, until answer: String) {
        let button = app.buttons["KI fragen"]
        if let text {
            type(text, into: "auftrag-text")
            waitUntilClearWhileTyping(button)
        }
        press(button, until: answer)
    }

    /// „Fahren“ ist in der ersten Sekunde gesperrt. Danach wartet die App
    /// 2,5 s auf die Bestätigung von Amadeus. So lange fragt der Test nichts
    /// ab: Jedes Abfragen hält die App an, auf einem trägen Rechner zu lange.
    private func drive(to room: String) {
        let button = app.buttons["auftrag-fahren"]
        waitUntilEnabled(button)
        press(button, until: "Amadeus fährt zu „\(room)“.", quietFor: 3)
    }

    /// Tippt und wartet auf die Wirkung. Auf einem trägen Rechner verrutscht
    /// die Ansicht manchmal zwischen Messen und Tippen, und der Tipp geht
    /// daneben; dann noch einmal. Doppelt senden kann das nichts: Nach einem
    /// Treffer ist der Knopf weg.
    private func press(_ button: XCUIElement, until part: String, quietFor pause: TimeInterval = 0) {
        for _ in 0..<4 {
            scroll(to: button)
            button.tap()
            Thread.sleep(forTimeInterval: pause)
            if text(part).waitForExistence(timeout: 12) || !button.exists { break }
        }
        waitForText(part)
    }

    private func waitUntilEnabled(_ button: XCUIElement) {
        let enabled = expectation(for: NSPredicate(format: "isEnabled == true"), evaluatedWith: button)
        wait(for: [enabled], timeout: 40)
    }

    /// Beim Tippen holt die App den Knopf unter dem Textfeld selbst über
    /// Tastatur und NOT-AUS.
    private func waitUntilClearWhileTyping(_ button: XCUIElement) {
        let deadline = Date().addingTimeInterval(20)
        while !isClear(button), Date() < deadline {
            Thread.sleep(forTimeInterval: 0.2)
        }
        capture("beim Tippen")
        XCTAssertTrue(isClear(button), "Der Knopf liegt beim Tippen verdeckt: \(button)")
    }

    @discardableResult
    private func type(_ text: String, into identifier: String) -> XCUIElement {
        let field = app.descendants(matching: .any)[identifier].firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 15))
        scroll(to: field)
        replaceText(of: field, with: text)
        return field
    }

    private func replaceText(of field: XCUIElement, with text: String) {
        XCTAssertTrue(field.waitForExistence(timeout: 15))
        let keyboard = app.keyboards.firstMatch
        // Die Tastatur des Feldes davor muss erst weg sein.
        let deadline = Date().addingTimeInterval(15)
        while keyboard.exists, Date() < deadline {
            Thread.sleep(forTimeInterval: 0.2)
        }
        for _ in 0..<4 {
            field.tap()
            if keyboard.waitForExistence(timeout: 8) { break }
        }
        if let value = field.value as? String, !value.isEmpty, value != field.placeholderValue {
            field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: value.count + 2))
        }
        field.typeText(text)
    }

    /// Ganz zu sehen: unter der Statusleiste und über dem NOT-AUS. Was
    /// dahinter liegt, hält der Test sonst für antippbar und träfe den NOT-AUS.
    private func isClear(_ element: XCUIElement) -> Bool {
        guard element.exists else { return false }
        let frame = element.frame
        let bar = button("NOT-AUS")
        let bottom = bar.exists ? bar.frame.minY - 8 : app.frame.maxY - 90
        return frame.height > 0 && frame.minY >= 55 && frame.maxY <= bottom
    }

    /// Schiebt die Liste, bis das Element zwischen Statusleiste und NOT-AUS
    /// liegt. Gezogen wird am rechten Rand, denn über der Karte verschöbe das
    /// die Karte, und in der oberen Hälfte: Mit offener Tastatur beginnt
    /// darunter der NOT-AUS.
    private func scroll(to element: XCUIElement) {
        func drag(from start: CGFloat, to end: CGFloat) {
            let from = app.coordinate(withNormalizedOffset: CGVector(dx: 0.985, dy: start))
            let to = app.coordinate(withNormalizedOffset: CGVector(dx: 0.985, dy: end))
            from.press(forDuration: 0.05, thenDragTo: to, withVelocity: .default, thenHoldForDuration: 0.1)
        }
        for _ in 0..<20 {
            if isClear(element) { return }
            // Kleine Schritte, damit das Element nicht übersprungen wird.
            let isBelow = !element.exists || element.frame.minY > app.frame.midY
            if isBelow { drag(from: 0.45, to: 0.25) } else { drag(from: 0.25, to: 0.37) }
        }
        capture("nicht erreichbar")
        XCTFail("Nicht erreichbar: \(element)")
    }

    /// Ein Text der Oberfläche, auch als Teil eines zusammengefassten Elements.
    private func text(_ part: String) -> XCUIElement {
        app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", part)).firstMatch
    }

    private func button(_ part: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label CONTAINS %@", part)).firstMatch
    }

    private func waitForText(_ part: String, timeout: TimeInterval = 30) {
        guard !text(part).waitForExistence(timeout: timeout) else { return }
        capture("Text fehlt")
        XCTFail("Text fehlt: \(part)")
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
