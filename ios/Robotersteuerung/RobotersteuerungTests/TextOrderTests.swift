import Foundation
import Testing
@testable import Robotersteuerung

// Regeln für „Auftrag in Worten“ (KI schlägt vor, Christopher bestätigt),
// ohne Netz und ohne Ansicht. Räume, Texte und Zahlen sind erfunden.

struct TextOrderTests {
    // MARK: Vertrag mit dem Auftragsdienst

    // Liest Dateien der Arbeitskopie über #filePath, also nicht auf einem
    // echten iPhone (wie `goalTolerancesMatchTheNav2ProfileOfTheRoomDrive`).
    #if !os(iOS) || targetEnvironment(simulator)
    /// Ein ganzer Auftrag gegen die gemeinsame Beispieldatei: Die App sendet
    /// genau diese Anfragen und versteht genau diese Antworten. Der Dienst
    /// prüft dieselbe Datei (`ki_auftraege/tests/test_app_beispiele.py`).
    @Test
    func aWholeOrderMatchesTheSharedExamples() throws {
        let examples = try sharedExamples()
        let steps = try #require(examples["ablauf"] as? [[String: Any]])
        #expect(steps.count == 5)
        var run = OrderRun(rooms: [
            TextOrderRoom(id: "bad-oben", name: "Bad oben"),
            TextOrderRoom(id: "bad-unten", name: "Bad unten"),
            TextOrderRoom(id: "kueche", name: "Küche")
        ])
        run.orderID = "app-beispiel-1"
        run.situation.location = .unknown

        func expectRequest(_ effect: TextOrderFlow.Effect?, example index: Int) throws {
            try expectSharedRequest(effect, steps[index])
        }
        func receiveAnswer(example index: Int) throws {
            run.receive(.success(try sharedDecision(steps[index])))
        }

        // 1. Rückfrage
        try expectRequest(
            run.start("  Fahr erst ins Bad,\ndann in die Küche "), example: 0
        )
        try receiveAnswer(example: 0)
        #expect(run.flow.phase == .question("Welchen Raum meinst du: „Bad oben“ oder „Bad unten“?"))
        // 2. erste Fahrt, Amadeus steht (unbestätigt) in der Küche
        run.situation.location = TextOrderLocation(roomID: "kueche", isConfirmed: false)
        try expectRequest(run.answer("das unten"), example: 1)
        try receiveAnswer(example: 1)
        #expect(run.proposal?.roomName == "Bad unten")
        #expect(run.proposal?.reason == "von dir bestätigt")
        #expect(run.confirm() == .drive(roomID: "bad-unten"))
        run.situation.location = TextOrderLocation(roomID: "bad-unten", isConfirmed: true)
        try expectRequest(run.driveEnds(.arrived, "Raumziel erreicht."), example: 2)
        // 3. zweite Fahrt scheitert
        try receiveAnswer(example: 2)
        #expect(run.confirm() == .drive(roomID: "kueche"))
        try expectRequest(run.driveEnds(.failed, "Weg versperrt – bitte freiräumen."), example: 3)
        // 4. zweiter Versuch gelingt
        try receiveAnswer(example: 3)
        #expect(run.confirm() == .drive(roomID: "kueche"))
        run.situation.location = TextOrderLocation(roomID: "kueche", isConfirmed: true)
        try expectRequest(run.driveEnds(.arrived, "Raumziel erreicht."), example: 4)
        // 5. fertig
        try receiveAnswer(example: 4)
        #expect(run.flow.phase == .ended(.finished("Alle genannten Räume sind erreicht.")))
        #expect(!run.flow.isActive)
    }

    /// Gibt es den gewünschten Raum nicht, fragt der Dienst nach einem
    /// ähnlichen. Nach dem „ja“ schlägt er ihn vor; gefahren wird auch dann
    /// erst nach dem Tipp auf „Fahren“.
    @Test
    func anUnknownRoomIsAskedForAndThenProposed() throws {
        let steps = try #require(try sharedExamples()["namensprobe"] as? [[String: Any]])
        #expect(steps.count == 2)
        var run = OrderRun(rooms: [
            TextOrderRoom(id: "gaeste-wc", name: "Gäste-WC"),
            TextOrderRoom(id: "kueche", name: "Küche")
        ])
        run.orderID = "app-beispiel-3"
        run.situation.location = .unknown

        try expectSharedRequest(run.start("Fahr ins Gästezimmer"), steps[0])
        run.receive(.success(try sharedDecision(steps[0])))
        #expect(run.flow.phase == .question(
            "Meinst du „Gäste-WC“? Einen Raum „Gästezimmer“ gibt es nicht."
        ))
        try expectSharedRequest(run.answer("ja"), steps[1])
        run.receive(.success(try sharedDecision(steps[1])))
        #expect(run.proposal?.roomName == "Gäste-WC")
        #expect(run.proposal?.reason == "von dir bestätigt")
        #expect(run.confirm() == .drive(roomID: "gaeste-wc"))
    }

    /// Versagt das Modell, antwortet der Dienst zwar „geht_nicht“. Das ist
    /// aber kein Urteil der KI und darf auch nicht so aussehen.
    @Test
    func aFailedModelIsNotTheVerdictOfTheAI() throws {
        let example = try #require(try sharedExamples()["rueckfall"] as? [String: Any])
        let answer = try #require(example["antwort"] as? [String: Any])
        #expect(answer["art"] as? String == "geht_nicht")
        let body = try JSONSerialization.data(withJSONObject: answer)
        #expect(throws: TextOrderServiceProblem.noProposal("Kein gültiger Vorschlag der KI.")) {
            try TextOrderProtocol.decision(from: body)
        }
        var run = OrderRun.at(.asking)
        run.receive(.failure(.noProposal("Kein gültiger Vorschlag der KI.")))
        let card = TextOrderCardContent(flow: run.flow, situation: run.situation, roomBlockingReason: nil)
        #expect(card.ending?.title == "KI ohne Vorschlag")
        #expect(card.ending?.detail == "Kein gültiger Vorschlag der KI. "
            + "Der Auftrag ist beendet; „Hinfahren“ geht wie immer.")
    }

    @Test
    func textIsCleanedLikeInTheService() throws {
        let cases = try #require(try sharedExamples()["saeubern"] as? [[String: Any]])
        #expect(cases.count == 8)
        for example in cases {
            let text = try #require(example["text"] as? String)
            let limit = try #require(example["hoechstens"] as? Int)
            let expected = try #require(example["sauber"] as? String)
            let clean = TextOrderText.clean(text, maximumLength: limit)
            #expect(Array(clean.unicodeScalars) == Array(expected.unicodeScalars), "\(text.debugDescription)")
        }
    }

    /// Die Zahlen und Namen des Vertrags stehen auf beiden Seiten. Weichen sie
    /// ab, schlägt dieser Test fehl und nicht erst der Auftrag am Roboter.
    @Test
    func limitsMatchThePythonContract() throws {
        let contract = try repositoryFile("ki_auftraege/auftrag/vertrag.py")
        let numbers = [
            ("MAX_ANFRAGE_BYTES", TextOrderLimits.maximumRequestBytes),
            ("MAX_AUFTRAG_ZEICHEN", TextOrderLimits.maximumOrderLength),
            ("MAX_RAEUME", TextOrderLimits.maximumRooms),
            ("MAX_RAUMNAME_ZEICHEN", TextOrderLimits.maximumRoomNameLength),
            ("MAX_ID_ZEICHEN", TextOrderLimits.maximumIDLength),
            ("MAX_MELDUNG_ZEICHEN", TextOrderLimits.maximumMessageLength),
            ("MAX_TEXT_ZEICHEN", TextOrderLimits.maximumTextLength),
            ("STANDARD_MAX_SCHRITTE", TextOrderLimits.maximumSteps),
            ("STANDARD_MAX_FRAGEN", TextOrderLimits.maximumQuestions),
            ("MAX_FEHLVERSUCHE_JE_RAUM", TextOrderLimits.maximumFailuresPerRoom)
        ]
        for (name, value) in numbers {
            #expect(pythonNumber(name, in: contract) == value, "\(name)")
        }
        #expect(contract.contains("ARTEN = ('fahre', 'frage', 'fertig', 'geht_nicht')"))
        #expect(contract.contains("ERGEBNISSE = ('angekommen', 'fehlgeschlagen', 'beendet', 'abgelehnt')"))
        #expect(
            pythonNumber("SCHEMA_VERSION", in: try repositoryFile("ki_auftraege/auftrag/__init__.py"))
                == TextOrderLimits.schemaVersion
        )

        let service = try repositoryFile("ki_auftraege/auftragsdienst.py")
        #expect(pythonNumber("STANDARD_PORT", in: service) == TextOrderServiceAddress.defaultPort)
        #expect(pythonNumber("CODE_LAENGE", in: service) == TextOrderPairingCode.length)
        #expect(service.contains("CODE_ZEICHEN = '\(TextOrderPairingCode.alphabet)'"))
        #expect(service.contains("CODE_KOPF = '\(TextOrderProtocol.pairingCodeHeader)'"))
        #expect(service.contains("'dienst': '\(TextOrderProtocol.serviceName)'"))
        #expect(service.contains("self.path != '\(TextOrderProtocol.statusPath)'"))
        #expect(service.contains("self.path != '\(TextOrderProtocol.decisionPath)'"))
        // Die App wartet länger, als der Dienst für zwei Versuche braucht.
        let timeout = try #require(
            service.range(of: #"'--zeitgrenze', type=float, default=[0-9.]+"#, options: .regularExpression)
        )
        let seconds = try #require(service[timeout].split(separator: "=").last.flatMap { Double($0) })
        let waiting = try #require(service.range(of: #"(?m)^WARTEN_S = [0-9.]+"#, options: .regularExpression))
        let wait = try #require(service[waiting].split(separator: " ").last.flatMap { Double($0) })
        #expect(TextOrderClient.decisionTimeout > wait + 2 * seconds)
    }
    #endif

    @Test
    func requestCarriesNoCoordinatesAndNamesUnknownPlacesAsNull() throws {
        let request = TextOrderRequest(
            orderID: "a-1", step: 1, text: "Fahr ins Bad",
            rooms: [TextOrderRoom(id: "bad", name: "Bad")],
            location: .unknown, history: []
        )
        let object = try jsonObject(TextOrderProtocol.requestBody(for: request))
        #expect(Set(object.keys) == [
            "schema_version", "auftrag_id", "schritt", "auftrag", "raeume", "standort", "verlauf"
        ])
        let room = try #require((object["raeume"] as? [[String: Any]])?.first)
        #expect(Set(room.keys) == ["id", "name"])
        let location = try #require(object["standort"] as? [String: Any])
        #expect(Set(location.keys) == ["raum_id", "bestaetigt"])
        #expect(location["raum_id"] is NSNull)
        #expect(location["bestaetigt"] as? Bool == false)
    }

    @Test
    func anOversizedRequestIsRefusedBeforeSending() throws {
        // 40 Räume mit den längsten erlaubten Namen aus 4-Byte-Zeichen und ein
        // voller Verlauf: größer als 32 KiB.
        let long = String(repeating: "😀", count: TextOrderLimits.maximumOrderLength)
        let rooms = (0..<TextOrderLimits.maximumRooms).map {
            TextOrderRoom(id: "raum-\($0)", name: String(repeating: "😀", count: 80))
        }
        let history = (1...8).map {
            TextOrderHistoryEntry.question(step: $0, question: String(long.prefix(300)), answer: long)
        }
        let request = TextOrderRequest(
            orderID: "a", step: 9, text: long, rooms: rooms, location: .unknown, history: history
        )
        #expect(throws: TextOrderServiceProblem.requestRefused("Sie ist zu groß.")) {
            try TextOrderProtocol.requestBody(for: request)
        }
    }

    @Test
    func onlyACompleteKnownAnswerIsUnderstood() throws {
        func body(_ changes: [String: Any?]) throws -> Data {
            var object: [String: Any] = [
                "schema_version": 1, "auftrag_id": "a-1", "schritt": 2, "art": "fahre",
                "raum_id": "bad", "raum_name": "Bad", "text": "Grund", "quelle": "modell"
            ]
            for (key, value) in changes {
                object[key] = value
            }
            return try JSONSerialization.data(withJSONObject: object)
        }
        #expect(try TextOrderProtocol.decision(from: body([:])) == TextOrderDecision(
            orderID: "a-1", step: 2, action: .drive(roomID: "bad", reason: "Grund")
        ))
        #expect(try TextOrderProtocol.decision(from: body(["art": "geht_nicht", "raum_id": nil])).action
            == .impossible("Grund"))
        // Ein langer oder mehrzeiliger Text wird gesäubert, nicht abgelehnt.
        let long = try TextOrderProtocol.decision(
            from: body(["art": "fertig", "text": "a\nb" + String(repeating: "x", count: 400)])
        )
        guard case let .finished(text) = long.action else {
            Issue.record("„fertig“ erwartet")
            return
        }
        #expect(text.hasPrefix("a bx"))
        #expect(TextOrderText.length(of: text) == TextOrderLimits.maximumTextLength)

        let unusable: [[String: Any?]] = [
            ["schema_version": 2], ["schema_version": nil], ["auftrag_id": nil], ["schritt": "2"],
            ["schritt": nil], ["art": "suche"], ["art": "Fahre"], ["art": nil], ["text": nil],
            ["raum_id": nil], ["raum_id": ""], ["raum_id": 3], ["art": "frage", "text": " \n"]
        ]
        for change in unusable {
            do {
                let decision = try TextOrderProtocol.decision(from: body(change))
                Issue.record("\(change) wurde verstanden: \(decision)")
            } catch let problem as TextOrderServiceProblem {
                guard case .unusableAnswer = problem else {
                    Issue.record("\(change): \(problem)")
                    continue
                }
            }
        }
        for text in ["", "null", "[]", "Kein JSON", "{\"art\":\"fertig\""] {
            #expect(throws: TextOrderServiceProblem.self) {
                try TextOrderProtocol.decision(from: Data(text.utf8))
            }
        }
    }

    @Test
    func serviceStatusAndErrorsAreTranslated() throws {
        let ready = Data("""
            {"schema_version":1,"dienst":"ki_auftraege","bereit":true,
             "modell":{"art":"lokal","name":"modell:9b"},"beschaeftigt":true}
            """.utf8)
        #expect(try TextOrderProtocol.serviceStatus(from: ready) == TextOrderServiceStatus(
            isReady: true, modelName: "modell:9b"
        ))
        for other in [
            "<html>Router</html>", "{}", "{\"dienst\":\"anderer\",\"schema_version\":1,\"bereit\":true}",
            "{\"dienst\":\"ki_auftraege\",\"schema_version\":2,\"bereit\":true}"
        ] {
            #expect(throws: TextOrderServiceProblem.notTheService) {
                try TextOrderProtocol.serviceStatus(from: Data(other.utf8))
            }
        }
        let empty = Data()
        #expect(TextOrderProtocol.problem(status: 401, body: empty) == .wrongCode)
        #expect(TextOrderProtocol.problem(status: 429, body: empty) == .tooManyRequests)
        #expect(TextOrderProtocol.problem(status: 503, body: empty) == .busy)
        #expect(TextOrderProtocol.problem(status: 404, body: empty) == .notTheService)
        #expect(TextOrderProtocol.problem(status: 302, body: empty) == .notTheService)
        #expect(TextOrderProtocol.problem(status: 500, body: empty) == .notTheService)
        #expect(TextOrderProtocol.problem(status: 413, body: empty) == .requestRefused(""))
        let refusal = Data("""
            {"fehler":"anfrage_ungueltig","feld":"raeume[0].id","grund":"doppelt"}
            """.utf8)
        #expect(TextOrderProtocol.problem(status: 400, body: refusal) == .requestRefused("raeume[0].id: doppelt"))
    }

    // MARK: Beginn

    @Test
    func anOrderStartsOnlyWhenHinfahrenWouldBePossible() {
        var run = OrderRun()
        #expect(TextOrderPolicy.startBlockingReason(run.situation) == nil)
        run.situation.blockingReason = "NOT-AUS ist aktiv."
        #expect(TextOrderPolicy.startBlockingReason(run.situation) == "NOT-AUS ist aktiv.")
        #expect(run.start("Fahr ins Bad") == nil)
        #expect(run.flow.phase == .idle)

        // Räume gerade unbekannt: nie „noch kein Raum“ behaupten.
        run.situation.blockingReason = nil
        run.situation.rooms = []
        run.situation.roomsAreKnown = false
        #expect(TextOrderPolicy.startBlockingReason(run.situation) == MapActionBarPolicy.hintRoomsUnknown)
        #expect(run.start("Fahr ins Bad") == nil)
        run.situation.roomsAreKnown = true
        #expect(TextOrderPolicy.startBlockingReason(run.situation) == TextOrderPolicy.noRoomsReason)
        #expect(run.start("Fahr ins Bad") == nil)
        run.situation.rooms = (0...TextOrderLimits.maximumRooms).map {
            TextOrderRoom(id: "r\($0)", name: "Raum \($0)")
        }
        #expect(TextOrderPolicy.startBlockingReason(run.situation) == TextOrderPolicy.tooManyRoomsReason)
        #expect(run.start("Fahr ins Bad") == nil)
        run.situation.rooms.removeLast()
        #expect(TextOrderPolicy.startBlockingReason(run.situation) == nil)

        // Leer, nur Leerraum, zu lang: nichts.
        #expect(TextOrderPolicy.draftState(" \n ") == .empty)
        #expect(run.start(" \n ") == nil)
        let limit = TextOrderLimits.maximumOrderLength
        #expect(TextOrderPolicy.draftState(String(repeating: "ä", count: limit)) == .ready)
        #expect(TextOrderPolicy.draftState(String(repeating: "ä", count: limit + 1)) == .tooLong)
        #expect(run.start(String(repeating: "ä", count: limit + 1)) == nil)
        #expect(run.flow == TextOrderFlow())

        guard case let .ask(request)? = run.start("Fahr ins Bad") else {
            Issue.record("Frage erwartet")
            return
        }
        #expect(request.step == 1 && request.orderID == "auftrag-1" && request.history.isEmpty)
        // Während ein Auftrag läuft, beginnt kein zweiter.
        #expect(run.start("Fahr in die Küche") == nil)
        #expect(run.flow.text == "Fahr ins Bad")
    }

    // MARK: Vorschlag und „Fahren“

    @Test
    func nothingDrivesWithoutTheTapAndATapSendsOnce() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        #expect(run.proposal?.roomName == "Bad")
        #expect(run.flow.currentRoomID == "bad")
        // Zeit vergeht, die Lage ändert sich: kein Senden.
        for _ in 0..<20 {
            run.now += 3
            #expect(run.observe() == nil)
        }
        #expect(run.confirm() == .drive(roomID: "bad"))
        #expect(run.confirm() == nil)
        #expect(run.confirm() == nil)
        run.situation.driveRequest = .pending
        #expect(run.observe() == nil)
        #expect(run.confirm() == nil)
        #expect(run.answer("Bad") == nil)
        guard case .driveRequested = run.flow.phase else {
            Issue.record("Bestätigung sollte ausstehen, war \(run.flow.phase)")
            return
        }
    }

    @Test
    func drivingIsLockedDuringTheFirstSecond() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        let shown = run.now
        #expect(run.flow.confirm(situation: run.situation, roomBlockingReason: nil, now: shown) == nil)
        #expect(run.flow.confirm(
            situation: run.situation, roomBlockingReason: nil, now: shown.addingTimeInterval(0.99)
        ) == nil)
        #expect(run.proposal != nil)
        #expect(run.flow.confirm(
            situation: run.situation, roomBlockingReason: nil, now: shown.addingTimeInterval(1)
        ) == .drive(roomID: "bad"))
        // Eine zurückgestellte Uhr sperrt nicht dauerhaft.
        #expect(TextOrderPolicy.isReadable(shownAt: shown, now: shown.addingTimeInterval(-5)))
    }

    @Test
    func theLockOfHinfahrenAlsoHoldsForAProposal() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        run.now += 2
        let blocked = run.flow.confirm(
            situation: run.situation, roomBlockingReason: "Standort nicht bestätigt.", now: run.now
        )
        #expect(blocked == nil)
        #expect(run.proposal?.problem == "Nicht gesendet: Standort nicht bestätigt.")
        // Ist der Grund weg, geht es erst nach einem neuen Tippen weiter.
        #expect(run.observe() == nil)
        #expect(run.confirm() == .drive(roomID: "bad"))
    }

    @Test
    func aDriveThatWasNotSentReturnsToTheProposal() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        #expect(run.confirm() == .drive(roomID: "bad"))
        run.flow.driveWasNotSent(reason: "Nicht gesendet: Keine Verbindung zu Amadeus.")
        #expect(run.proposal?.problem == "Nicht gesendet: Keine Verbindung zu Amadeus.")
        #expect(run.observe() == nil)
        #expect(run.confirm() == .drive(roomID: "bad"))
        #expect(run.proposal == nil)
        // Ohne offene Fahrt ist die Meldung ohne Wirkung.
        var idle = TextOrderFlow()
        idle.driveWasNotSent(reason: "x")
        #expect(idle == TextOrderFlow())
    }

    @Test
    func noEndsTheOrderWithoutAskingAgain() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.flow.decline(now: run.now)
        #expect(run.flow.isAsking, "Ohne Vorschlag gibt es nichts abzulehnen")
        run.propose("bad")
        run.flow.decline(now: run.now)
        #expect(run.flow.phase == .ended(.declined))
        #expect(run.flow.endedAt == run.now)
        #expect(run.flow.steps.first?.content == .drive(
            .init(roomID: "bad", roomName: "Bad", wasSent: false, result: .declined)
        ))
        #expect(run.confirm() == nil)
        #expect(run.observe() == nil)
    }

    // MARK: Fahrt und Ergebnis

    @Test
    func onlyTheNewEndOfTheOwnDriveCounts() {
        var run = OrderRun()
        // Vor dem Auftrag kam Amadeus schon einmal im Bad an.
        run.situation.lastOutcome = run.outcome("bad", .arrived, "Raumziel erreicht.")
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        #expect(run.confirm() == .drive(roomID: "bad"))
        run.situation.driveRequest = .pending
        #expect(run.observe() == nil, "Das alte Ende gehört nicht zu dieser Fahrt")
        run.situation.driveRequest = .none
        run.situation.mission = .driving(roomID: "bad")
        #expect(run.observe() == nil)
        guard case .driving = run.flow.phase else {
            Issue.record("Fahrt erwartet, war \(run.flow.phase)")
            return
        }
        // Das Ende einer Fahrt in einen anderen Raum zählt nicht.
        run.situation.lastOutcome = run.outcome("kueche", .arrived, "")
        #expect(run.observe() == nil)
        guard case .driving = run.flow.phase else {
            Issue.record("Fahrt erwartet, war \(run.flow.phase)")
            return
        }
        // Erst das neue Ende im Bad.
        run.now += 5
        run.situation.mission = .idle
        run.situation.lastOutcome = run.outcome("bad", .arrived, "Raumziel erreicht.")
        guard case let .ask(request)? = run.observe() else {
            Issue.record("Nächste Frage erwartet")
            return
        }
        #expect(request.step == 2)
        #expect(request.history == [
            .drive(step: 1, roomID: "bad", result: .arrived, message: "Raumziel erreicht.")
        ])
        #expect(run.observe() == nil, "Dasselbe Ende löst nichts noch einmal aus")
    }

    @Test
    func aVeryShortDriveIsUnderstoodFromItsEndAlone() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        #expect(run.confirm() == .drive(roomID: "bad"))
        run.situation.lastOutcome = run.outcome("bad", .arrived, "Raumziel erreicht.")
        guard case .ask? = run.observe() else {
            Issue.record("Nächste Frage erwartet, war \(run.flow.phase)")
            return
        }
    }

    @Test
    func theSecondFailureOfTheSameDriveEndsTheOrder() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        _ = run.confirm()
        guard case let .ask(second)? = run.driveEnds(.failed, "Weg versperrt") else {
            Issue.record("Nach dem ersten Scheitern wird die KI noch einmal gefragt")
            return
        }
        #expect(second.history == [
            .drive(step: 1, roomID: "bad", result: .failed, message: "Weg versperrt")
        ])
        // Dazwischen ein anderer Raum: Das erste Scheitern zählt weiter.
        run.propose("kueche")
        _ = run.confirm()
        guard case .ask? = run.driveEnds(.arrived, "") else {
            Issue.record("Nächste Frage erwartet")
            return
        }
        run.propose("bad")
        _ = run.confirm()
        #expect(run.driveEnds(.failed, "Weg versperrt") == nil)
        #expect(run.flow.phase == .ended(.failedTwice(roomName: "Bad")))
    }

    @Test
    func aCanceledDriveEndsTheOrder() {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        _ = run.confirm()
        #expect(run.driveEnds(.canceled, "Raumfahrt abgebrochen.") == nil)
        #expect(run.flow.phase == .ended(.driveStopped(arrived: false, message: "Raumfahrt abgebrochen.")))
    }

    /// „Fahrt abbrechen“ kurz vor dem Ziel: Amadeus meldet noch „angekommen“
    /// (oder „gescheitert“). Wer abbricht, will keinen nächsten Vorschlag.
    @Test(arguments: [RoomDriveOutcome.Result.arrived, .failed])
    func cancelingADriveEndsTheOrderWhateverTheRobotReports(result: RoomDriveOutcome.Result) {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        _ = run.confirm()
        run.driveRuns("bad")
        run.situation.driveRequest = .canceling
        #expect(run.observe() == nil)
        run.situation.driveRequest = .none
        #expect(run.driveEnds(result, "Ende") == nil)
        #expect(run.flow.phase == .ended(.driveStopped(arrived: result == .arrived, message: "Ende")))
    }

    /// Der Abbruch ging verloren oder wurde nicht angenommen, Amadeus fährt
    /// noch: „Auftrag beenden“ muss dann noch einmal anhalten.
    @Test
    func endingTheOrderStopsAgainAfterAFailedCancel() {
        var run = OrderRun.at(.driving)
        run.situation.driveRequest = .canceling
        run.situation.canCancelDrive = false
        #expect(run.observe() == nil)
        #expect(run.card().stage == .driving("Abbruch gesendet. Der Auftrag endet mit dieser Fahrt."))
        #expect(run.card().endButton?.title == "Auftrag beenden")
        for failed in [TextOrderSituation.DriveRequest.unconfirmed, .refused("Abbruch nicht angenommen"), .none] {
            var copy = run
            copy.situation.driveRequest = failed
            copy.situation.canCancelDrive = true
            #expect(copy.observe() == nil)
            #expect(copy.card().stage == .driving(
                "Der Abbruch hat nicht geklappt. Der Auftrag endet trotzdem mit dieser Fahrt."
            ))
            #expect(copy.card().endButton == .init(title: "Anhalten und Auftrag beenden", isEnabled: true))
            #expect(copy.flow.endByUser(now: copy.now) == .cancelDrive)
            #expect(copy.flow.phase == .ended(.byUser(stopsDrive: true)))
        }
    }

    @Test
    func refusedUnconfirmedAndLostDrivesEndTheOrder() {
        func requested() -> OrderRun {
            var run = OrderRun()
            _ = run.start("Fahr ins Bad")
            run.propose("bad")
            _ = run.confirm()
            return run
        }
        var run = requested()
        run.situation.driveRequest = .refused("Abgelehnt: Kein Ziel")
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.driveRefused("Abgelehnt: Kein Ziel")))

        run = requested()
        run.situation.driveRequest = .unconfirmed
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.driveUnconfirmed))

        // Angenommen, aber nie eine Fahrt und nie ein Ergebnis.
        run = requested()
        run.situation.driveRequest = .none
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.driveEndUnknown))

        // Während der Fahrt: Ein fremder Text der Anfrage zählt nicht mehr,
        // ein veralteter Status heißt warten, kein Ergebnis heißt Ende.
        run = requested()
        run.driveRuns("bad")
        run.situation.driveRequest = .refused("Abgelehnt: anderes")
        #expect(run.observe() == nil && run.flow.isActive)
        run.situation.mission = .unknown
        #expect(run.observe() == nil && run.flow.isActive)
        run.situation.mission = .idle
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.driveEndUnknown))

        for mission in [TextOrderSituation.Mission.driving(roomID: "kueche"), .driving(roomID: nil), .other] {
            run = requested()
            run.driveRuns("bad")
            run.situation.mission = mission
            #expect(run.observe() == nil)
            #expect(run.flow.phase == .ended(.driveEndUnknown))
        }
    }

    // MARK: Ende ohne die KI

    /// NOT-AUS, Verbindungsende, Verlassen des Reiters: aus jeder Phase, und
    /// danach geschieht nichts mehr von selbst.
    @Test(arguments: OrderRun.Stage.allCases)
    func everyStageEndsWithoutTheAI(stage: OrderRun.Stage) {
        let driving = stage == .driveRequested || stage == .driving
        var run = OrderRun.at(stage)
        run.situation.estopActive = true
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.emergencyStop))
        run.situation.estopActive = false
        run.expectNothingContinues()

        run = OrderRun.at(stage)
        run.situation.connectionUp = false
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.connectionLost(whileDriving: driving)))
        run.situation.connectionUp = true
        run.expectNothingContinues()

        run = OrderRun.at(stage)
        run.flow.leave(.tab, now: run.now)
        #expect(run.flow.phase == .ended(.leftTab(whileDriving: driving)))
        run.expectNothingContinues()

        run = OrderRun.at(stage)
        run.flow.leave(.background, now: run.now)
        #expect(run.flow.phase == .ended(.inBackground(whileDriving: driving)))
        run.expectNothingContinues()

        // „Auftrag beenden“ hält eine laufende Fahrt mit an. Solange die
        // Bestätigung aussteht, ist es gesperrt.
        run = OrderRun.at(stage)
        #expect(run.flow.canEndByUser == (stage != .driveRequested))
        let effect = run.flow.endByUser(now: run.now)
        switch stage {
        case .driveRequested:
            #expect(effect == nil && run.flow.isActive)
        case .driving:
            #expect(effect == .cancelDrive)
            #expect(run.flow.phase == .ended(.byUser(stopsDrive: true)))
            #expect(run.flow.endByUser(now: run.now) == nil, "Der Abbruch geht genau einmal hinaus")
            run.expectNothingContinues()
        case .asking, .proposal, .question:
            #expect(effect == nil)
            #expect(run.flow.phase == .ended(.byUser(stopsDrive: false)))
            run.expectNothingContinues()
        }
    }

    @Test
    func emergencyStopWinsOverEverythingElse() {
        // NOT-AUS und Verbindungsende zugleich, oder NOT-AUS zusammen mit dem
        // Ende der Fahrt: Es gilt der NOT-AUS.
        var run = OrderRun.at(.driving)
        run.situation.estopActive = true
        run.situation.connectionUp = false
        run.situation.lastOutcome = run.outcome("bad", .arrived, "")
        #expect(run.observe() == nil)
        #expect(run.flow.phase == .ended(.emergencyStop))
        // Auch „Fahren“ und „Antworten“ sehen zuerst nach.
        run = OrderRun.at(.proposal)
        run.situation.estopActive = true
        #expect(run.confirm() == nil)
        #expect(run.flow.phase == .ended(.emergencyStop))
        run = OrderRun.at(.question)
        run.situation.estopActive = true
        #expect(run.answer("Bad") == nil)
        #expect(run.flow.phase == .ended(.emergencyStop))
        run = OrderRun.at(.asking)
        run.situation.estopActive = true
        run.propose("bad")
        #expect(run.flow.phase == .ended(.emergencyStop))
    }

    @Test
    func anotherDriveEndsAWaitingOrder() {
        for stage in [OrderRun.Stage.asking, .proposal, .question] {
            for mission in [TextOrderSituation.Mission.driving(roomID: "bad"), .other] {
                var run = OrderRun.at(stage)
                run.situation.mission = mission
                #expect(run.observe() == nil)
                #expect(run.flow.phase == .ended(.otherDrive))
            }
            var run = OrderRun.at(stage)
            run.situation.driveRequest = .pending
            #expect(run.observe() == nil)
            #expect(run.flow.phase == .ended(.otherDrive))
            // Alte Meldungen zur Anfrage und ein veralteter Status enden nichts.
            run = OrderRun.at(stage)
            run.situation.driveRequest = .refused("alt")
            run.situation.mission = .unknown
            #expect(run.observe() == nil && run.flow.isActive)
        }
    }

    @Test
    func aForgottenProposalOrQuestionExpires() {
        for stage in [OrderRun.Stage.proposal, .question] {
            var run = OrderRun.at(stage)
            let shown = run.now
            #expect(run.flow.expiresAt == shown.addingTimeInterval(300))
            run.now = shown.addingTimeInterval(299)
            #expect(run.observe() == nil && run.flow.isActive)
            run.now = shown.addingTimeInterval(300)
            // Auch ein Tippen in diesem Augenblick kommt zu spät.
            var tapped = run
            #expect(tapped.flow.confirm(
                situation: tapped.situation, roomBlockingReason: nil, now: tapped.now
            ) == nil)
            #expect(tapped.answer("Bad") == nil)
            #expect(tapped.flow.phase == .ended(.noReply))
            #expect(run.observe() == nil)
            #expect(run.flow.phase == .ended(.noReply))
            run.expectNothingContinues()
        }
        // Ein abgewiesenes „Fahren“ verlängert die Frist nicht.
        var run = OrderRun.at(.proposal)
        let expiry = run.flow.expiresAt
        run.now += 100
        _ = run.flow.confirm(situation: run.situation, roomBlockingReason: "gesperrt", now: run.now)
        #expect(run.flow.expiresAt == expiry)
        // Während gefragt oder gefahren wird, läuft keine Frist.
        for stage in [OrderRun.Stage.asking, .driveRequested, .driving] {
            var waiting = OrderRun.at(stage)
            #expect(waiting.flow.expiresAt == nil)
            waiting.now += 3_600
            #expect(waiting.observe() == nil && waiting.flow.isActive)
        }
    }

    @Test
    func theStepBudgetEndsTheOrder() {
        var run = OrderRun()
        _ = run.start("Fahr immer hin und her")
        for step in 1...TextOrderLimits.maximumSteps {
            #expect(run.flow.stepNumber == step)
            run.propose(step.isMultiple(of: 2) ? "bad" : "kueche")
            _ = run.confirm()
            let effect = run.driveEnds(.arrived, "")
            if step < TextOrderLimits.maximumSteps {
                guard case let .ask(request)? = effect else {
                    Issue.record("Schritt \(step): nächste Frage erwartet")
                    return
                }
                #expect(request.step == step + 1 && request.history.count == step)
            } else {
                #expect(effect == nil)
            }
        }
        #expect(run.flow.phase == .ended(.stepLimit))
    }

    // MARK: Antworten der KI

    @Test
    func aServiceProblemEndsTheOrder() {
        for problem in [
            TextOrderServiceProblem.unreachable, .timedOut, .wrongCode, .busy, .unusableAnswer("x")
        ] {
            var run = OrderRun.at(.asking)
            run.receive(.failure(problem))
            #expect(run.flow.phase == .ended(.service(problem)))
            run.expectNothingContinues()
        }
    }

    @Test
    func lateAndForeignAnswersHaveNoEffect() {
        var run = OrderRun.at(.asking)
        let first = run.request!
        // Beendet, bevor die Antwort kam.
        _ = run.flow.endByUser(now: run.now)
        let ended = run.flow
        run.receive(.success(run.decision(.drive(roomID: "bad", reason: ""))), for: first)
        #expect(run.flow == ended)
        // Neuer Auftrag: Die Antwort auf den alten gilt nicht.
        run.orderID = "auftrag-2"
        _ = run.start("Fahr in die Küche")
        let asking = run.flow
        run.receive(.success(TextOrderDecision(
            orderID: "auftrag-1", step: 1, action: .drive(roomID: "bad", reason: "")
        )), for: first)
        #expect(run.flow == asking)
        // Antwort auf die richtige Frage, aber mit fremder Kennung oder
        // falschem Schritt: unbrauchbar.
        for decision in [
            TextOrderDecision(orderID: "auftrag-1", step: 1, action: .finished("ok")),
            TextOrderDecision(orderID: "auftrag-2", step: 2, action: .finished("ok"))
        ] {
            var copy = run
            copy.receive(.success(decision))
            guard case .ended(.service(.unusableAnswer)) = copy.flow.phase else {
                Issue.record("Unbrauchbar erwartet, war \(copy.flow.phase)")
                continue
            }
        }
        // Zweimal dieselbe Antwort: Die zweite trifft keinen fragenden Auftrag.
        let answered = run.request!
        run.propose("kueche")
        let proposed = run.flow
        run.receive(.success(run.decision(.finished("ok"))), for: answered)
        #expect(run.flow == proposed)
    }

    @Test
    func theAppChecksTheProposalAgain() {
        // Ein Raum, den die App der KI nie genannt hat.
        var run = OrderRun.at(.asking)
        run.propose("keller")
        #expect(run.flow.phase == .ended(.service(.unusableAnswer(
            "Der vorgeschlagene Raum steht nicht in der Raumliste."
        ))))
        // Die Räume sind inzwischen unbekannt oder geändert: Dafür kann die KI
        // nichts. Der Vorschlag steht da, gesperrt von der Prüfung wie bei
        // „Hinfahren“, mit dem Namen aus der App.
        run = OrderRun.at(.asking)
        run.situation.rooms = []
        run.situation.roomsAreKnown = false
        run.propose("bad")
        #expect(run.proposal?.roomName == "Bad")
        run.now += 2
        #expect(run.flow.confirm(
            situation: run.situation, roomBlockingReason: "Raum nicht in der aktuellen Karte.", now: run.now
        ) == nil)
        #expect(run.proposal?.problem == "Nicht gesendet: Raum nicht in der aktuellen Karte.")
        // Die dritte Rückfrage gibt es nicht.
        run = OrderRun.at(.asking)
        for _ in 0..<TextOrderLimits.maximumQuestions {
            run.receive(.success(run.decision(.question("Welcher Raum?"))))
            #expect(run.answer(" ") == nil, "Leere Antwort: ohne Wirkung")
            guard case .ask? = run.answer("Bad") else {
                Issue.record("Nächste Frage erwartet, war \(run.flow.phase)")
                return
            }
        }
        run.receive(.success(run.decision(.question("Welcher Raum?"))))
        guard case .ended(.service(.unusableAnswer)) = run.flow.phase else {
            Issue.record("Ende erwartet, war \(run.flow.phase)")
            return
        }
    }

    @Test
    func finishedAndImpossibleEndTheOrder() {
        var run = OrderRun.at(.asking)
        run.receive(.success(run.decision(.finished("Alles erledigt."))))
        #expect(run.flow.phase == .ended(.finished("Alles erledigt.")))
        run.expectNothingContinues()
        run = OrderRun.at(.asking)
        run.receive(.success(run.decision(.impossible("Holen kann Amadeus nicht."))))
        #expect(run.flow.phase == .ended(.impossible("Holen kann Amadeus nicht.")))
        run.expectNothingContinues()
    }

    /// Zehntausende zufällige Ereignisfolgen. Was immer geschieht: Gefahren
    /// wird nur nach „Fahren“ auf einen freien Vorschlag und je Vorschlag
    /// höchstens einmal; nach einem Ende geschieht nichts; der Verlauf passt
    /// immer zum Vertrag.
    @Test
    func randomEventsNeverDriveWithoutATap() {
        var random = SeededGenerator(seed: 20_261_224)
        var drives = 0
        var ends: Set<String> = []
        for _ in 0..<6_000 {
            var run = OrderRun()
            _ = run.start("Fahr ins Bad")
            for _ in 0..<40 {
                let before = run.flow
                run.now += Double.random(in: 0...2, using: &random)
                var effect: TextOrderFlow.Effect?
                var tapped = false
                var blocked = false
                switch Int.random(in: 0..<12, using: &random) {
                case 0...2:
                    let room = ["bad", "kueche", "flur", "fremd"].randomElement(using: &random)!
                    run.propose(room)
                case 3:
                    run.receive(.success(run.decision(.question("Welcher?"))))
                case 4...6:
                    tapped = true
                    blocked = Int.random(in: 0..<4, using: &random) == 0
                    effect = run.flow.confirm(
                        situation: run.situation,
                        roomBlockingReason: blocked ? "gesperrt" : nil,
                        now: run.now
                    )
                case 7:
                    effect = run.answer("Bad")
                case 8...10:
                    run.situation = run.randomSituation(using: &random)
                    effect = run.observe()
                default:
                    if Int.random(in: 0..<6, using: &random) == 0 {
                        effect = run.flow.endByUser(now: run.now)
                    }
                }
                run.note(effect)
                switch effect {
                case let .drive(roomID):
                    drives += 1
                    guard case let .proposal(proposal) = before.phase else {
                        Issue.record("Fahrt ohne Vorschlag: \(before.phase)")
                        return
                    }
                    #expect(tapped && !blocked && proposal.roomID == roomID)
                    #expect(run.now.timeIntervalSince(proposal.shownAt) >= TextOrderPolicy.minimumReadingTime)
                    #expect(!run.situation.estopActive && run.situation.connectionUp)
                case let .ask(request):
                    #expect((1...TextOrderLimits.maximumSteps).contains(request.step))
                    let numbers = request.history.map { entry -> Int in
                        switch entry {
                        case let .drive(step, _, _, _), let .question(step, _, _):
                            return step
                        }
                    }
                    #expect(numbers == numbers.sorted() && Set(numbers).count == numbers.count)
                    #expect(numbers.allSatisfy { $0 < request.step })
                case .cancelDrive:
                    guard case .driving = before.phase else {
                        Issue.record("Abbruch ohne Fahrt: \(before.phase)")
                        return
                    }
                case .none:
                    break
                }
                if case let .ended(reason) = run.flow.phase {
                    ends.insert(String(String(describing: reason).prefix { $0 != "(" }))
                    run.expectNothingContinues()
                    break
                }
            }
        }
        // Der Zufall kam überall vorbei, sonst prüfte dieser Test wenig.
        #expect(drives > 2_000)
        #expect(ends.isSuperset(of: [
            "byUser", "emergencyStop", "connectionLost", "otherDrive", "service", "failedTwice",
            "driveStopped", "driveRefused", "driveUnconfirmed", "driveEndUnknown"
        ]), "\(ends.sorted())")
    }

    // MARK: Lage von Amadeus

    @Test
    func missionStatusIsReadFailClosed() throws {
        func status(_ state: String, _ command: [String: Any]) throws -> MissionStatus {
            let object: [String: Any] = ["state": state, "active_command": command]
            return try JSONDecoder().decode(
                MissionStatus.self, from: JSONSerialization.data(withJSONObject: object)
            )
        }
        typealias Mission = TextOrderSituation.Mission
        let toBath: [String: Any] = ["type": "go_to_room", "room": "Bad", "room_id": "bad"]
        #expect(Mission(status: nil, isFresh: true) == .unknown)
        #expect(Mission(status: try status("running", toBath), isFresh: false) == .unknown)
        #expect(Mission(status: try status("running", toBath), isFresh: true) == .driving(roomID: "bad"))
        #expect(Mission(status: try status("running", ["type": "go_to_room", "room": "Bad"]), isFresh: true)
            == .driving(roomID: nil))
        #expect(Mission(status: try status("running", ["type": "explore"]), isFresh: true) == .other)
        #expect(Mission(status: try status("unbekannt", [:]), isFresh: true) == .other)
        for state in ["idle", "success", "failed", "canceled"] {
            #expect(Mission(status: try status(state, toBath), isFresh: true) == .idle)
        }
    }

    @Test
    func onlyRoomsWithAGoalAreOfferedAndTheLocationIsNeverGuessed() throws {
        let square = [MapPoint(x: 0, y: 0), MapPoint(x: 2, y: 0), MapPoint(x: 2, y: 2), MapPoint(x: 0, y: 2)]
        let shifted = square.map { MapPoint(x: $0.x + 1.5, y: $0.y) }
        let goal = SemanticNavigationGoal(x: 1, y: 1, yaw: 0)
        let bath = try SemanticRoom(id: "bad", name: "Bad", color: nil, polygon: square, navigationGoal: goal)
        let hall = try SemanticRoom(id: "flur", name: "Flur", color: nil, polygon: shifted)
        #expect(TextOrderSituation.rooms(from: [bath, hall]) == [TextOrderRoom(id: "bad", name: "Bad")])
        // Ein unsichtbarer Name wird durch die ID ersetzt.
        let invisible = try SemanticRoom(
            id: "leer", name: "\u{2060}\u{2060}", color: nil, polygon: square, navigationGoal: goal
        )
        #expect(TextOrderSituation.rooms(from: [invisible]) == [TextOrderRoom(id: "leer", name: "leer")])

        func pose(_ x: Double, _ y: Double) throws -> RobotPose {
            try RobotPose(
                positionX: x, positionY: y, positionZ: 0,
                orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1, frameID: "map"
            )
        }
        func location(_ marker: RobotPoseMarkerState) -> TextOrderLocation {
            TextOrderSituation.location(marker: marker, rooms: [bath, hall])
        }
        #expect(location(.visible(try pose(0.5, 1), .confirmed))
            == TextOrderLocation(roomID: "bad", isConfirmed: true))
        #expect(location(.visible(try pose(0.5, 1), .notConfirmed))
            == TextOrderLocation(roomID: "bad", isConfirmed: false))
        #expect(location(.visible(try pose(0.5, 1), .unknown))
            == TextOrderLocation(roomID: "bad", isConfirmed: false))
        // In zwei Räumen zugleich, in einem ohne Fahrziel, in keinem, ohne Punkt.
        #expect(location(.visible(try pose(1.8, 1), .confirmed)) == .unknown)
        #expect(location(.visible(try pose(3, 1), .confirmed)) == .unknown)
        #expect(location(.visible(try pose(9, 9), .confirmed)) == .unknown)
        #expect(location(.outsideMap(.confirmed)) == .unknown)
        #expect(location(.hidden) == .unknown)
    }

    // MARK: Einstellungen

    @Test
    func onlyAddressesInTheHouseAreAccepted() {
        let accepted = [
            "192.168.178.40": "http://192.168.178.40:8765",
            " 10.0.0.7 ": "http://10.0.0.7:8765",
            "172.16.0.1:9000": "http://172.16.0.1:9000",
            "172.31.255.254": "http://172.31.255.254:8765",
            "169.254.3.4": "http://169.254.3.4:8765",
            "http://192.168.178.40:8765/": "http://192.168.178.40:8765",
            "HTTP://KI-Rechner.local": "http://ki-rechner.local:8765",
            "ki-rechner": "http://ki-rechner:8765",
            "localhost:8766": "http://localhost:8766",
            "127.0.0.1": "http://127.0.0.1:8765",
            // Mit führender Null läse das System „010“ als 8: eine öffentliche
            // Adresse. Gemeint und gespeichert ist die Zahl, die dasteht.
            "010.0.0.7": "http://10.0.0.7:8765",
            "192.168.002.040": "http://192.168.2.40:8765"
        ]
        for (input, expected) in accepted {
            #expect(TextOrderServiceAddress.normalized(input) == .success(expected), "\(input)")
        }
        #expect(TextOrderServiceAddress.normalized("  ") == .failure(.empty))
        for input in [
            "8.8.8.8", "192.186.178.40", "172.32.0.1", "11.0.0.1", "ki-rechner.fritz.box",
            "beispiel.de", "192.168.178", "192.168.178.400", "192.168.178.40.1", "local.beispiel.de",
            "127.1", "134744072", "0x08080808", "0x7f.0.0.1"
        ] {
            #expect(TextOrderServiceAddress.normalized(input) == .failure(.notInHouse), "\(input)")
        }
        for input in [
            "https://192.168.178.40", "ws://192.168.178.40", "http://", "http://nutzer:wort@192.168.178.40",
            "192.168.178.40/pfad", "192.168.178.40?x=1", "192.168.178.40:0", "192.168.178.40:70000",
            "ki rechner", "..local", "192.168.178.40:abc", "kï-rechner"
        ] {
            #expect(TextOrderServiceAddress.normalized(input) == .failure(.unreadable), "\(input)")
        }
        // Was gespeichert ist, wird beim Laden unverändert wieder erkannt,
        // ebenso die kurze Form, die in der Einstellung steht.
        for expected in accepted.values {
            #expect(TextOrderServiceAddress.normalized(expected) == .success(expected))
            let short = TextOrderServiceAddress.short(expected)
            #expect(TextOrderServiceAddress.normalized(short) == .success(expected))
        }
        #expect(TextOrderServiceAddress.short("http://192.168.178.40:8765") == "192.168.178.40")
        #expect(TextOrderServiceAddress.short("http://172.16.0.1:9000") == "172.16.0.1:9000")
    }

    @Test
    func thePairingCodeIsReadForgivinglyButChecked() {
        #expect(TextOrderPairingCode.normalized("ABCD-EFGH-JKMN") == "ABCD-EFGH-JKMN")
        #expect(TextOrderPairingCode.normalized(" abcd efgh jkmn\n") == "ABCD-EFGH-JKMN")
        #expect(TextOrderPairingCode.normalized("abcdefghjkmn") == "ABCD-EFGH-JKMN")
        #expect(TextOrderPairingCode.normalized("abcd–efgh—jkmn") == "ABCD-EFGH-JKMN")
        #expect(TextOrderPairingCode.normalized("2345-6789-WXYZ") == "2345-6789-WXYZ")
        for wrong in ["", "ABCD-EFGH-JKM", "ABCD-EFGH-JKMNP", "ABCD-EFGH-JKM0", "ABCD-EFGH-JKMI", "ÄBCD-EFGH-JKMN"] {
            #expect(TextOrderPairingCode.normalized(wrong) == nil, "\(wrong)")
        }
    }

    // MARK: Textfeld

    /// „Senden“ auf der Tastatur fügt nur einen Umbruch ein, auch mitten im
    /// Text; Eingefügtes sendet nichts von selbst.
    @Test
    func theReturnKeySendsAndPastingDoesNot() {
        let policy = TextOrderPolicy.textWithoutReturn
        #expect(policy("Fahr ins Bad", "Fahr ins Bad\n") == "Fahr ins Bad")
        #expect(policy("Fahr ins Bad", "Fahr\n ins Bad") == "Fahr ins Bad")
        #expect(policy("Fahr ins Bad", "\nFahr ins Bad") == "Fahr ins Bad")
        #expect(policy("", "\n") == "")
        // Mit dem Umbruch übernimmt die Tastatur noch eine Verbesserung.
        #expect(policy("Fahr in die Kuche", "Fahr in die Küche\n") == "Fahr in die Küche")
        // Getippt oder gelöscht, ohne Umbruch.
        #expect(policy("Fahr", "Fahre") == nil)
        #expect(policy("a\nb", "a\nbc") == nil)
        #expect(policy("a\nb", "ab") == nil)
        // Eingefügt: mehrere Zeilen, oder ein längerer Text mit Umbruch.
        #expect(policy("", "Fahr ins Bad\nund in die Küche\n") == nil)
        #expect(policy("", "Fahr erst ins Bad und dann in die Küche\n") == nil)
    }

    // MARK: Karte

    @Test
    func theCardSaysWhatHappensInEveryStage() {
        func card(_ run: OrderRun, blocked: String? = nil) -> TextOrderCardContent {
            run.card(blocked: blocked)
        }
        var run = OrderRun()
        #expect(card(run).stage == .input(blockedReason: nil))
        #expect(card(run).endButton == nil && card(run).orderText == nil && card(run).ending == nil)
        run.situation.blockingReason = "Standort nicht bestätigt."
        #expect(card(run).stage == .input(blockedReason: "Standort nicht bestätigt."))

        run = OrderRun.at(.asking)
        #expect(card(run).stage == .asking(since: run.now))
        #expect(card(run).orderText == "Fahr ins Bad")
        #expect(card(run).endButton == .init(title: "Auftrag beenden", isEnabled: true))

        run = OrderRun.at(.proposal)
        #expect(card(run, blocked: "Eine Fahrt läuft.").stage == .proposal(.init(
            roomName: "Bad", title: "KI schlägt vor: „Bad“", reason: "Grund",
            blockedReason: "Eine Fahrt läuft.", problem: nil
        )))
        #expect(card(run).endButton == nil, "„Nein“ beendet den Auftrag schon")
        #expect(card(run).log.isEmpty)

        run = OrderRun.at(.question)
        #expect(card(run).stage == .question("Welcher Raum?"))
        #expect(card(run).endButton?.isEnabled == true)

        run = OrderRun.at(.driveRequested)
        #expect(card(run).stage == .driveRequested("Fahrt zu „Bad“ gesendet – warte auf Bestätigung …"))
        #expect(card(run).endButton?.isEnabled == false)

        run = OrderRun.at(.driving)
        #expect(card(run).stage == .driving("Amadeus fährt zu „Bad“."))
        #expect(card(run).endButton == .init(title: "Anhalten und Auftrag beenden", isEnabled: true))
        // Ohne frischen Status behauptet die Karte nicht, dass er fährt.
        run.situation.mission = .unknown
        #expect(card(run).stage == .driving(MapActionBarDrive.staleNote))

        // Protokoll: Ergebnis, Nein, Rückfrage; ohne Ergebnis nur nach dem Ende.
        run = OrderRun.at(.driving)
        _ = run.driveEnds(.failed, "Weg versperrt")
        #expect(card(run).log == [.init(id: 1, text: "„Bad“: gescheitert – Weg versperrt", tone: .danger)])
        run.receive(.success(run.decision(.question("Trotzdem?"))))
        #expect(card(run).log.count == 1)
        _ = run.answer("Ja, noch einmal")
        #expect(card(run).log.last?.text == "Trotzdem? – „Ja, noch einmal“")
        run.propose("bad")
        run.flow.decline(now: run.now)
        #expect(card(run).log.last?.text == "„Bad“: Nein")
        #expect(card(run).endedAt == run.now)
        #expect(card(run).ending == .init(
            title: "Auftrag beendet", detail: "Du hast „Nein“ getippt.", tone: .neutral
        ))
        #expect(card(run).stage == .input(blockedReason: nil))

        // Ohne Ergebnis: Wurde gefahren, ist es unbekannt; sonst gab es nur
        // einen Vorschlag.
        for (stage, line) in [
            (OrderRun.Stage.proposal, "„Bad“: nur vorgeschlagen, nicht gefahren"),
            (.driveRequested, "„Bad“: Ergebnis unbekannt"),
            (.driving, "„Bad“: Ergebnis unbekannt")
        ] {
            run = OrderRun.at(stage)
            #expect(card(run).endedAt == nil)
            run.situation.estopActive = true
            _ = run.observe()
            #expect(card(run).log.last?.text == line)
            #expect(card(run).ending?.tone == .danger)
        }
        run = OrderRun()
        _ = run.start("Fahr ins Bad")
        run.propose("bad")
        _ = run.confirm()
        run.flow.driveWasNotSent(reason: "Nicht gesendet.")
        run.flow.leave(.tab, now: run.now)
        #expect(card(run).log.last?.text == "„Bad“: nur vorgeschlagen, nicht gefahren")
    }

    @Test
    func everyEndAndEveryProblemHasAPlainText() {
        let problems: [TextOrderServiceProblem] = [
            .notConfigured, .unreachable, .timedOut, .wrongCode, .busy, .tooManyRequests,
            .modelNotReady("modell:9b"), .modelNotReady(""), .notTheService, .blockedBySystem,
            .requestRefused("feld: grund"), .requestRefused(""), .unusableAnswer("Grund."),
            .noProposal("KI nicht erreichbar."), .noProposal("")
        ]
        for problem in problems {
            #expect(!problem.label.isEmpty && problem.label.count <= 24, "\(problem.label)")
            #expect(problem.message.hasSuffix(".") || problem.message.hasSuffix("?")
                || problem.message.hasSuffix(")"), "\(problem.message)")
        }
        let ends: [TextOrderEnd] = [
            .finished("Fertig."), .impossible("Geht nicht."), .declined, .byUser(stopsDrive: true),
            .byUser(stopsDrive: false), .emergencyStop, .connectionLost(whileDriving: true),
            .connectionLost(whileDriving: false), .leftTab(whileDriving: true), .leftTab(whileDriving: false),
            .inBackground(whileDriving: true), .inBackground(whileDriving: false),
            .otherDrive, .noReply, .stepLimit, .failedTwice(roomName: "Bad"),
            .driveStopped(arrived: false, message: "Raumfahrt abgebrochen."),
            .driveStopped(arrived: true, message: "Raumziel erreicht."),
            .driveRefused("Abgelehnt: Grund"), .driveUnconfirmed, .driveEndUnknown, .noRooms, .roomsUnknown
        ] + problems.map(TextOrderEnd.service)
        for end in ends {
            #expect(!end.ending.title.isEmpty)
        }
        // Meldungen des Roboters kommen ohne Punkt.
        #expect(TextOrderEnd.driveRefused("Abgelehnt: Es laeuft bereits eine Mission").ending.detail
            == "Abgelehnt: Es laeuft bereits eine Mission. Der Auftrag ist beendet.")
        #expect(TextOrderEnd.driveStopped(arrived: false, message: "").ending.detail == "")
        // Ob er noch fährt, weiß die App nach dem Verbindungsende nicht.
        #expect(TextOrderEnd.connectionLost(whileDriving: true).ending.detail
            == "Der Auftrag ist beendet. Womöglich fährt Amadeus diese eine Fahrt noch zu Ende.")
        #expect(TextOrderEnd.connectionLost(whileDriving: false).ending.detail == "Der Auftrag ist beendet.")
        #expect(TextOrderServiceState.ready(modelName: "x").label == "KI bereit")
        #expect(TextOrderServiceState.problem(.unreachable).label == "KI nicht erreichbar")
        #expect(TextOrderServiceState.problem(.unreachable).tone == .danger)
    }
}

// MARK: - Hilfen

/// Ein Auftrag samt gespielter Lage von Amadeus.
struct OrderRun {
    enum Stage: CaseIterable, Sendable {
        case asking, proposal, question, driveRequested, driving
    }

    var flow = TextOrderFlow()
    var now = Date(timeIntervalSinceReferenceDate: 800_000_000)
    var orderID = "auftrag-1"
    var situation: TextOrderSituation
    /// Letzte Frage an den Dienst.
    private(set) var request: TextOrderRequest?

    init(rooms: [TextOrderRoom] = [
        TextOrderRoom(id: "bad", name: "Bad"),
        TextOrderRoom(id: "kueche", name: "Küche"),
        TextOrderRoom(id: "flur", name: "Flur")
    ]) {
        situation = TextOrderSituation(
            connectionUp: true,
            estopActive: false,
            mission: .idle,
            driveRequest: .none,
            canCancelDrive: false,
            lastOutcome: nil,
            roomsAreKnown: true,
            rooms: rooms,
            location: TextOrderLocation(roomID: "flur", isConfirmed: true),
            blockingReason: nil
        )
    }

    /// Ein Auftrag „Fahr ins Bad“ in der gewünschten Phase.
    static func at(_ stage: Stage) -> OrderRun {
        var run = OrderRun()
        _ = run.start("Fahr ins Bad")
        switch stage {
        case .asking:
            break
        case .question:
            run.receive(.success(run.decision(.question("Welcher Raum?"))))
        case .proposal, .driveRequested, .driving:
            run.propose("bad")
            guard stage != .proposal else { break }
            _ = run.confirm()
            run.situation.driveRequest = .pending
            _ = run.observe()
            if stage == .driving {
                run.driveRuns("bad")
            }
        }
        return run
    }

    var proposal: TextOrderFlow.Proposal? {
        if case let .proposal(proposal) = flow.phase { return proposal }
        return nil
    }

    func card(blocked: String? = nil) -> TextOrderCardContent {
        TextOrderCardContent(flow: flow, situation: situation, roomBlockingReason: blocked)
    }

    mutating func start(_ text: String) -> TextOrderFlow.Effect? {
        note(flow.start(text: text, orderID: orderID, situation: situation, now: now))
    }

    mutating func observe() -> TextOrderFlow.Effect? {
        note(flow.observe(situation, now: now))
    }

    mutating func answer(_ text: String) -> TextOrderFlow.Effect? {
        note(flow.answer(text, situation: situation, now: now))
    }

    /// „Fahren“, nachdem der Vorschlag lange genug zu lesen war.
    mutating func confirm() -> TextOrderFlow.Effect? {
        now += 2
        return note(flow.confirm(situation: situation, roomBlockingReason: nil, now: now))
    }

    mutating func receive(
        _ answer: Result<TextOrderDecision, TextOrderServiceProblem>,
        for asked: TextOrderRequest? = nil
    ) {
        guard let asked = asked ?? request else { return }
        flow.receive(answer, for: asked, situation: situation, now: now)
    }

    mutating func propose(_ roomID: String) {
        receive(.success(decision(.drive(roomID: roomID, reason: "Grund"))))
    }

    func decision(_ action: TextOrderDecision.Action) -> TextOrderDecision {
        TextOrderDecision(orderID: flow.orderID, step: flow.stepNumber, action: action)
    }

    /// Amadeus hat den Auftrag angenommen und fährt.
    mutating func driveRuns(_ roomID: String) {
        situation.driveRequest = .none
        situation.mission = .driving(roomID: roomID)
        situation.canCancelDrive = true
        _ = observe()
    }

    /// Die laufende Fahrt des Auftrags endet so.
    mutating func driveEnds(
        _ result: RoomDriveOutcome.Result,
        _ message: String
    ) -> TextOrderFlow.Effect? {
        guard let roomID = flow.currentRoomID else {
            Issue.record("Keine Fahrt, die enden könnte: \(flow.phase)")
            return nil
        }
        driveRuns(roomID)
        now += 10
        situation.mission = .idle
        situation.canCancelDrive = false
        situation.lastOutcome = outcome(roomID, result, message)
        return observe()
    }

    func outcome(
        _ roomID: String,
        _ result: RoomDriveOutcome.Result,
        _ message: String
    ) -> RoomDriveOutcome {
        RoomDriveOutcome(roomName: roomID, roomID: roomID, result: result, message: message, finishedAt: now)
    }

    @discardableResult
    mutating func note(_ effect: TextOrderFlow.Effect?) -> TextOrderFlow.Effect? {
        if case let .ask(asked)? = effect {
            request = asked
        }
        return effect
    }

    /// Nach dem Ende: Weder Zeit noch neue Lage, späte Antworten oder Tippen
    /// auf alte Knöpfe bewirken etwas.
    func expectNothingContinues() {
        var copy = self
        let ended = copy.flow
        copy.now += 60
        copy.situation.connectionUp = true
        copy.situation.estopActive = false
        copy.situation.mission = .idle
        copy.situation.driveRequest = .none
        #expect(copy.observe() == nil)
        copy.situation.lastOutcome = copy.outcome("bad", .arrived, "")
        #expect(copy.observe() == nil)
        copy.propose("bad")
        #expect(copy.confirm() == nil)
        #expect(copy.answer("Bad") == nil)
        #expect(copy.flow.endByUser(now: copy.now) == nil)
        copy.flow.decline(now: copy.now)
        copy.flow.leave(.tab, now: copy.now)
        copy.flow.leave(.background, now: copy.now)
        copy.flow.driveWasNotSent(reason: "x")
        #expect(copy.flow == ended)
    }

    /// Irgendeine Lage, meist eine harmlose.
    func randomSituation(using random: inout SeededGenerator) -> TextOrderSituation {
        var next = situation
        next.connectionUp = Int.random(in: 0..<60, using: &random) != 0
        next.estopActive = Int.random(in: 0..<60, using: &random) == 0
        let room = ["bad", "kueche", "flur"].randomElement(using: &random)!
        let own = flow.currentRoomID ?? room
        switch Int.random(in: 0..<10, using: &random) {
        case 0...4:
            next.mission = flow.currentRoomID != nil && proposal == nil ? .driving(roomID: own) : .idle
        case 5...6:
            next.mission = .idle
        case 7:
            next.mission = .unknown
        case 8:
            next.mission = .driving(roomID: room)
        default:
            next.mission = .other
        }
        switch Int.random(in: 0..<12, using: &random) {
        case 0...6:
            next.driveRequest = proposal == nil && flow.currentRoomID != nil ? .pending : .none
        case 7...8:
            next.driveRequest = .none
        case 9:
            next.driveRequest = .canceling
        case 10:
            next.driveRequest = .refused("Abgelehnt")
        default:
            next.driveRequest = .unconfirmed
        }
        if Int.random(in: 0..<3, using: &random) == 0 {
            let results: [RoomDriveOutcome.Result] = [.arrived, .failed, .failed, .failed, .canceled]
            next.lastOutcome = outcome(
                Int.random(in: 0..<4, using: &random) == 0 ? room : own,
                results.randomElement(using: &random)!,
                "Meldung"
            )
        }
        return next
    }
}

/// Zufall, der bei jedem Lauf gleich ist (SplitMix64).
struct SeededGenerator: RandomNumberGenerator {
    private var state: UInt64

    init(seed: UInt64) {
        state = seed
    }

    mutating func next() -> UInt64 {
        state &+= 0x9E37_79B9_7F4A_7C15
        var value = state
        value = (value ^ (value >> 30)) &* 0xBF58_476D_1CE4_E5B9
        value = (value ^ (value >> 27)) &* 0x94D0_49BB_1331_11EB
        return value ^ (value >> 31)
    }
}

private func jsonObject(_ data: Data) throws -> [String: Any] {
    try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
}

#if !os(iOS) || targetEnvironment(simulator)
/// Die App sendet genau die Anfrage aus dem gemeinsamen Beispiel.
private func expectSharedRequest(_ effect: TextOrderFlow.Effect?, _ step: [String: Any]) throws {
    let expected = try #require(step["anfrage"] as? [String: Any])
    let number = expected["schritt"] ?? "?"
    guard case let .ask(request)? = effect else {
        Issue.record("Schritt \(number): Frage an den Dienst erwartet, war \(String(describing: effect))")
        return
    }
    let sent = try jsonObject(TextOrderProtocol.requestBody(for: request))
    #expect(NSDictionary(dictionary: sent) == NSDictionary(dictionary: expected), "Schritt \(number)")
}

/// Die Antwort aus dem gemeinsamen Beispiel, so gelesen wie vom Dienst.
private func sharedDecision(_ step: [String: Any]) throws -> TextOrderDecision {
    let answer = try #require(step["antwort"] as? [String: Any])
    return try TextOrderProtocol.decision(from: JSONSerialization.data(withJSONObject: answer))
}

private func sharedExamples() throws -> [String: Any] {
    try jsonObject(Data(try repositoryFile("ki_auftraege/tests/app_beispiele.json").utf8))
}

/// Datei der Arbeitskopie, von dieser Testdatei aus nach oben gesucht.
private func repositoryFile(_ path: String, from file: String = #filePath) throws -> String {
    var directory = URL(fileURLWithPath: file).deletingLastPathComponent()
    for _ in 0..<8 {
        let candidate = directory.appendingPathComponent(path)
        if FileManager.default.fileExists(atPath: candidate.path) {
            return try String(contentsOf: candidate, encoding: .utf8)
        }
        directory.deleteLastPathComponent()
    }
    Issue.record("Arbeitskopie mit \(path) nicht gefunden")
    throw CocoaError(.fileNoSuchFile)
}

/// `NAME = 32 * 1024` am Zeilenanfang einer Python-Datei; ein Kommentar
/// dahinter zählt nicht.
private func pythonNumber(_ name: String, in text: String) -> Int? {
    let values = text.components(separatedBy: "\n").compactMap { line -> Int? in
        guard line.hasPrefix("\(name) = ") else { return nil }
        let expression = line.dropFirst("\(name) = ".count).prefix { $0 != "#" }
        let factors = expression.split(separator: "*").map {
            Int($0.trimmingCharacters(in: .whitespaces))
        }
        return factors.reduce(1) { result, factor in
            guard let result, let factor else { return nil }
            return result * factor
        }
    }
    return values.count == 1 ? values[0] : nil
}
#endif
