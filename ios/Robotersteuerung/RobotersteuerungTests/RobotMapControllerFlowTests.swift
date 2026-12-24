import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import Testing
@testable import Robotersteuerung

// Ablauf im echten RobotMapController, ohne Netz: Die Prüfnaht
// (RobotMapControllerSeam) zählt gesendete Frames, gibt empfangene Frames in
// die Empfangsschleife und stellt die Uhr. Der Socket wird nie gestartet.
// Alle Zahlen sind synthetische Testwerte, keine Koordinaten der Wohnung.
//
// Läuft im iOS-Test-Target (Xcode). `swift test` mit dem Package.swift
// dieses Ordners baut den Controller nicht mit und lässt die Datei aus.

@Suite(.serialized)
struct RobotMapControllerFlowTests {
    // MARK: Hinfahren und Fahrt abbrechen

    @Test @MainActor
    func driveSendsOneGoToRoomPerTapAndCancelSendsOneCancel() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        try await link.deliverRoomDriveReady(on: socket)

        let room = try #require(c.displayedRooms.first { $0.id == "room-test" })
        #expect(c.roomDriveBlockingReason == nil)
        #expect(c.storedGoalIssue(for: room) == nil)
        #expect(c.canDrive(to: room))
        let goFrame = try MapRosbridgeProtocol.goToRoomFrame(room: room)
        let cancelFrame = try MapRosbridgeProtocol.cancelMissionFrame()
        let active: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-test"]

        // Ein Tippen: genau ein go_to_room.
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestState == .pending(.drive(roomName: "Testraum")))
        #expect(await eventually { link.count(goFrame) == 1 })
        // Weitere Tipps, solange die Anfrage offen ist: nichts.
        c.driveToRoom(id: "room-test")
        c.driveToRoom(id: "room-test")
        #expect(!c.canDrive(to: room))
        #expect(c.roomDriveBlockingReason == "Auftrag gesendet – warte auf Bestätigung.")
        // Ein unveränderter Status bestätigt nichts.
        await link.deliver(try flowMissionFrame("idle"), on: socket)
        #expect(c.roomDriveRequestState == .pending(.drive(roomName: "Testraum")))
        await link.settle()
        #expect(link.count(goFrame) == 1)

        // Annahme kommt nur über den Missionsstatus.
        await link.deliver(try flowMissionFrame("running", active: active), on: socket)
        #expect(c.roomDriveRequestState == .succeeded("Fahrt zu „Testraum“ angenommen."))
        #expect(c.roomDriveBlockingReason == "Eine Fahrt läuft.")
        #expect(c.canCancelRoomDrive)

        // „Fahrt abbrechen“: genau ein cancel, auch bei mehreren Tipps.
        c.cancelRoomDrive()
        #expect(c.roomDriveRequestState == .pending(.cancel))
        #expect(!c.canCancelRoomDrive)
        #expect(await eventually { link.count(cancelFrame) == 1 })
        c.cancelRoomDrive()
        c.cancelRoomDrive()
        #expect(c.roomDriveRequestState == .pending(.cancel))
        await link.settle()
        #expect(link.count(cancelFrame) == 1)
        await link.deliver(try flowMissionFrame("running", active: active, cancelPending: true), on: socket)
        #expect(c.roomDriveRequestState == .succeeded("Abbruch angenommen – Amadeus hält an."))
        await link.deliver(try flowMissionFrame("canceled", active: active), on: socket)
        #expect(c.canDrive(to: room))

        // Ablehnung beendet die Anfrage; nichts wird wiederholt.
        c.driveToRoom(id: "room-test")
        #expect(await eventually { link.count(goFrame) == 2 })
        await link.deliver(
            try flowMissionFrame("canceled", active: active, rejection: "NOT-AUS aktiv oder unbekannt - keine Raumfahrt"),
            on: socket
        )
        #expect(c.roomDriveRequestState == .rejected("Abgelehnt: NOT-AUS aktiv oder unbekannt - keine Raumfahrt"))

        // Ohne Bestätigung: nach 2,5 s „unbestätigt“, nichts wird wiederholt.
        c.driveToRoom(id: "room-test")
        #expect(await eventually { link.count(goFrame) == 3 })
        link.now += 2.4
        c.refreshLiveSignals()
        #expect(c.roomDriveRequestState == .pending(.drive(roomName: "Testraum")))
        link.now += 0.2
        c.refreshLiveSignals()
        guard case .unconfirmed = c.roomDriveRequestState else {
            Issue.record("Erwartet: unbestätigt, war \(c.roomDriveRequestState)")
            return
        }
        await link.settle()
        #expect(link.count(goFrame) == 3)
        // Die Signale sind jetzt veraltet: gesperrt, bis sie frisch sind.
        #expect(!c.canDrive(to: room))
        try await link.deliverRoomDriveReady(on: socket, mission: "canceled", active: active)
        #expect(c.canDrive(to: room))

        // NOT-AUS aktiv: nichts gesendet.
        await link.deliver(try flowBoolFrame("/safety/estop", true), on: socket)
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestState == .failed("Nicht gesendet: NOT-AUS ist aktiv."))
        await link.deliver(try flowBoolFrame("/safety/estop", false), on: socket)

        // Gespeichertes Fahrziel zu eng für 50 cm: gesperrt, nichts gesendet.
        let tight = try #require(c.displayedRooms.first { $0.id == "room-eng" })
        #expect(c.storedGoalIssue(for: tight) == "Fahrziel zu eng (mindestens 50 cm frei) – bitte neu setzen")
        #expect(c.roomDriveBlockingReason == nil)
        #expect(!c.canDrive(to: tight))
        #expect(c.roomsWithNavigationGoal.map(\.id) == ["room-test", "room-eng"])
        let framesBefore = link.sentFrames.count
        c.driveToRoom(id: "room-eng")
        #expect(c.roomDriveRequestState ==
            .failed("Nicht gesendet: Fahrziel zu eng (mindestens 50 cm frei) – bitte neu setzen"))
        // Raum ohne Fahrziel: ebenso nichts.
        c.driveToRoom(id: "room-flur")
        #expect(c.roomDriveRequestState == .failed("Nicht gesendet: „Flur“ hat kein Fahrziel."))
        await link.settle()
        #expect(link.sentFrames.count == framesBefore)

        c.stop()
        await link.finish()
    }

    // MARK: NOT-AUS über die Kartenverbindung

    @Test @MainActor
    func emergencyStopTriggersOnceTimesOutAndReleasesOnlyWhenConfirmedActive() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        let trigger = try MapRosbridgeProtocol.estopRequestFrame(active: true)
        let release = try MapRosbridgeProtocol.estopRequestFrame(active: false)

        // Vor dem ersten /safety/estop: kein Empfänger, nichts sendbar.
        #expect(!c.canSendEmergencyRequest)
        #expect(flowPresentation(c, controlCanSend: false) == .unavailableNotice)
        c.requestEstop(active: true)
        #expect(!c.estopRequestPending)
        #expect(c.estopNotice == "Nicht gesendet: Kein Sicherheitsknoten auf dieser Verbindung.")

        await link.deliver(try flowBoolFrame("/safety/estop", false), on: socket)
        #expect(c.canSendEmergencyRequest && c.estopReceiverSeen && c.estopIsFresh)
        #expect(c.estopActive == false && c.emergencyStopStatus == .clear)
        #expect(c.estopNotice == nil)
        #expect(flowPresentation(c, controlCanSend: true) == .mapConnection)
        #expect(MapEmergencyStopPolicy.tapAction(estopActive: c.estopActive) == .trigger)

        // Freigeben ohne aktiven NOT-AUS: nichts gesendet.
        c.requestEstop(active: false)
        #expect(!c.estopRequestPending)
        #expect(c.estopNotice == "Freigabe nicht gesendet: Der Sicherheitsstatus ist nicht aktuell.")

        // Auslösen: sofort, genau einmal; angezeigt wird erst die Rückmeldung.
        c.requestEstop(active: true)
        #expect(c.estopRequestPending)
        #expect(c.estopActive == false)
        #expect(await eventually { link.count(trigger) == 1 })
        c.requestEstop(active: true)
        await link.settle()
        #expect(link.count(trigger) == 1)

        // Ohne Rückmeldung: nach 2,5 s Hinweis, nichts wiederholt; der
        // Zustand ist dann unbekannt, ein Tippen löst nur wieder aus.
        link.now += 2.4
        c.refreshLiveSignals()
        #expect(c.estopRequestPending)
        link.now += 0.2
        c.refreshLiveSignals()
        #expect(!c.estopRequestPending)
        #expect(c.estopNotice == "Keine Bestätigung der NOT-AUS-Anforderung erhalten.")
        #expect(c.estopActive == nil && !c.estopIsFresh)
        #expect(MapEmergencyStopPolicy.tapAction(estopActive: c.estopActive) == .trigger)
        c.requestEstop(active: false)
        #expect(!c.estopRequestPending)
        await link.settle()
        #expect(link.count(trigger) == 1)
        #expect(link.count(release) == 0)

        // Rückmeldung „aktiv“: erst jetzt aktiv, und ein Tippen fragt nach.
        await link.deliver(try flowBoolFrame("/safety/estop", true), on: socket)
        #expect(c.estopActive == true && c.emergencyStopStatus == .active)
        #expect(MapEmergencyStopPolicy.tapAction(estopActive: c.estopActive) == .askToRelease)
        #expect(MapEmergencyStopPolicy.releaseRoute(
            confirmedFor: .mapConnection,
            current: flowPresentation(c, controlCanSend: false),
            mapEstopFreshlyActive: c.estopIsFresh && c.estopActive == true,
            controlEstopFreshlyActive: false
        ) == .mapConnection)

        // Bis zur bestätigten Freigabe veraltet: nichts gesendet.
        link.now += 2.6
        c.refreshLiveSignals()
        #expect(MapEmergencyStopPolicy.releaseRoute(
            confirmedFor: .mapConnection,
            current: flowPresentation(c, controlCanSend: false),
            mapEstopFreshlyActive: c.estopIsFresh && c.estopActive == true,
            controlEstopFreshlyActive: false
        ) == nil)
        c.requestEstop(active: false)
        #expect(!c.estopRequestPending)
        #expect(c.estopNotice == "Freigabe nicht gesendet: Der Sicherheitsstatus ist nicht aktuell.")
        await link.settle()
        #expect(link.count(release) == 0)

        // Frisch aktiv und bestätigt: genau eine Freigabe.
        await link.deliver(try flowBoolFrame("/safety/estop", true), on: socket)
        c.requestEstop(active: false)
        #expect(c.estopRequestPending)
        #expect(c.estopNotice == nil)
        #expect(await eventually { link.count(release) == 1 })
        c.requestEstop(active: false)
        await link.settle()
        #expect(link.count(release) == 1)
        #expect(c.estopActive == true)
        await link.deliver(try flowBoolFrame("/safety/estop", false), on: socket)
        #expect(!c.estopRequestPending)
        #expect(c.estopActive == false && c.emergencyStopStatus == .clear)
        #expect(link.count(trigger) == 1)

        c.stop()
        await link.finish()
    }

    // MARK: Verbindungsende, neue Verbindung, Empfänger vergessen

    @Test @MainActor
    func liveSignalsResetOnCloseAndOpenAndReceiverIsForgottenAfterFiveSilentSeconds() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        try await link.deliverRoomDriveReady(on: socket)
        guard case .visible = c.robotPoseMarker else {
            Issue.record("Punkt erwartet, war \(c.robotPoseMarker)")
            return
        }
        #expect(c.robotPoseMarker.caption == "Standort bestätigt")
        #expect(c.localizationReadySeen && c.localizationReadyFresh == true)
        #expect(c.estopReceiverOnConnection && c.estopActive == false && c.estopIsFresh)
        #expect(c.roomDriveModeDetected && c.missionStatus != nil && c.missionStatusIsFresh)

        // Offene Anfragen beim Verbindungsende.
        c.driveToRoom(id: "room-test")
        c.requestEstop(active: true)
        let room = try #require(c.displayedRooms.first { $0.id == "room-test" })
        let goFrame = try MapRosbridgeProtocol.goToRoomFrame(room: room)
        let trigger = try MapRosbridgeProtocol.estopRequestFrame(active: true)
        #expect(await eventually { link.count(goFrame) == 1 && link.count(trigger) == 1 })

        // rosbridge schließt die Verbindung: Werte der alten Verbindung weg.
        c.urlSession(URLSession.shared, webSocketTask: socket, didCloseWith: .goingAway, reason: nil)
        #expect(await eventually { !c.connectionIsUp })
        #expect(c.robotPoseMarker == .hidden)
        #expect(!c.localizationReadySeen && c.localizationReadyFresh == nil)
        #expect(c.estopActive == nil && !c.estopIsFresh && !c.estopReceiverOnConnection)
        #expect(!c.estopRequestPending)
        #expect(c.estopNotice == "Verbindung beendet – ob der NOT-AUS ankam, ist unbekannt.")
        #expect(c.roomDriveRequestState == .unconfirmed(
            "Verbindung beendet, bevor der Roboter den Auftrag bestätigt hat. Nichts wird wiederholt."
        ))
        #expect(!c.roomDriveModeDetected && c.missionStatus == nil && !c.missionStatusIsFresh)
        // Die unbestätigte Anfrage kann der Roboter angenommen haben: Die
        // Leiste sagt, dass unbekannt ist, ob Amadeus fährt; Räume gesperrt.
        let interrupted = try #require(c.interruptedRoomDrive)
        #expect(interrupted.roomName == "Testraum" && interrupted.lastState == "idle")
        #expect(c.roomEditDriveLockReason == RoomDrivePolicy.roomEditLockedUnknownDriveReason)
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now)) ==
            .driveInterrupted(MapActionBarInterruptedDrive(
                roomName: "Testraum",
                requestProblem: "Verbindung beendet, bevor der Roboter den Auftrag bestätigt hat. Nichts wird wiederholt."
            )))
        // Der Empfänger bleibt gemerkt: kein Knopf über die Kartenverbindung,
        // aber nie ausgeblendet; kann die Steuerverbindung senden, deren Knopf.
        #expect(c.estopReceiverSeen)
        #expect(!c.canSendEmergencyRequest)
        #expect(c.emergencyStopStatus == .offline)
        #expect(flowPresentation(c, controlCanSend: false) == .noConnection)
        #expect(flowPresentation(c, controlCanSend: true) == .controlConnection)
        // Ohne neue Verbindung erlischt er nicht, auch nach einer Minute.
        link.now += 60
        c.refreshLiveSignals()
        #expect(c.estopReceiverSeen)
        #expect(flowPresentation(c, controlCanSend: false) == .noConnection)

        // Neue Verbindung („Erneut“): ohne Werte der alten, nichts nachgesendet.
        c.retry()
        let reopened = try await link.openLatestSocket(of: c)
        #expect(reopened !== socket)
        #expect(c.connectionIsUp)
        #expect(c.robotPoseMarker == .hidden && c.estopActive == nil)
        #expect(!c.estopReceiverOnConnection && !c.roomDriveModeDetected)
        #expect(c.estopNotice == "Verbindung beendet – ob der NOT-AUS ankam, ist unbekannt.")
        #expect(c.estopReceiverSeen)
        #expect(flowPresentation(c, controlCanSend: false) == .noConnection)
        await link.settle()
        #expect(link.count(goFrame) == 1 && link.count(trigger) == 1)

        // Ohne /safety/estop auf der neuen Verbindung: nach 5 s vergessen,
        // gezählt ab dem Öffnen. Ebenso die unterbrochene Fahrt, wenn die
        // neue Verbindung gar keinen Missionsstatus liefert.
        #expect(c.interruptedRoomDrive == interrupted)
        link.now += 4.5
        c.refreshLiveSignals()
        #expect(c.estopReceiverSeen)
        #expect(c.interruptedRoomDrive == interrupted)
        link.now += 0.7
        c.refreshLiveSignals()
        #expect(!c.estopReceiverSeen)
        #expect(c.interruptedRoomDrive == nil)
        #expect(flowPresentation(c, controlCanSend: false) == .unavailableNotice)
        #expect(flowPresentation(c, controlCanSend: true) == .controlConnection)

        // Meldet sich der NOT-AUS wieder, gilt er für diese Verbindung,
        // auch wenn sein Zustand später veraltet.
        await link.deliver(try flowBoolFrame("/safety/estop", false), on: reopened)
        #expect(c.estopReceiverSeen && c.estopReceiverOnConnection && c.canSendEmergencyRequest)
        #expect(c.estopNotice == nil)
        #expect(flowPresentation(c, controlCanSend: false) == .mapConnection)
        link.now += 60
        c.refreshLiveSignals()
        #expect(c.estopActive == nil && c.estopReceiverSeen && c.canSendEmergencyRequest)

        // Tab verlassen: Abmelderahmen über dieselbe Naht, Empfänger gemerkt.
        let teardown = try MapRosbridgeProtocol.connectionTeardownFrames()
        c.stop()
        #expect(c.streamState == .inactive)
        #expect(c.estopReceiverSeen && !c.canSendEmergencyRequest)
        #expect(await eventually { link.sentFrames.suffix(teardown.count).elementsEqual(teardown) })
        await link.finish()
    }

    // MARK: Kartenleiste: schon am Fahrziel (K-6b: „Noch 0.00 m bis zum Raumziel“)

    @Test @MainActor
    func amadeusAtTheGoalBlocksDrivingWithItsReasonAndSendsNothing() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        // Amadeus steht am Fahrziel von „Testraum“ (0,8 | 1,0 | 0,0), 0,25 rad gedreht.
        try await link.deliverRoomDriveReady(on: socket, pose: (0.8, 1.0, 0.25))
        let room = try #require(c.displayedRooms.first { $0.id == "room-test" })
        let reason = "Amadeus steht schon am Fahrziel von „Testraum“."
        #expect(c.roomDriveBlockingReason == nil)
        #expect(c.storedGoalIssue(for: room) == nil)
        #expect(c.alreadyAtGoalReason(for: room) == reason)
        #expect(c.roomDriveBlockingReason(for: room) == reason)
        #expect(!c.canDrive(to: room))
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now, selected: room)) ==
            .room(MapActionBarRoom(
                roomID: "room-test", roomName: "Testraum", goal: .stored,
                goalChoicesOpen: false, editBlockedReason: nil, drive: .blocked(reason)
            )))

        // „Hinfahren“ trotzdem ausgelöst: nichts gesendet, mit Grund und Zeit.
        let framesBefore = link.sentFrames.count
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestState == .failed("Nicht gesendet: \(reason)"))
        #expect(c.roomDriveRequestChangedAt == link.now)
        #expect(c.roomDriveRequestNotice == .problem("Nicht gesendet: \(reason)", at: link.now))
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now, selected: room)) ==
            .driveRequest(.problem("Nicht gesendet: \(reason)", at: link.now)))
        // Derselbe Grund noch einmal ist eine neue Rückmeldung (neue Zeit).
        link.now += 0.5
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestNotice == .problem("Nicht gesendet: \(reason)", at: link.now))
        await link.settle()
        #expect(link.sentFrames.count == framesBefore)

        // Ohne Standortbestätigung gilt der allgemeine Grund, nie „schon am Ziel“.
        await link.deliver(try flowBoolFrame("/localization/ready", false), on: socket)
        #expect(c.alreadyAtGoalReason(for: room) == nil)
        #expect(c.roomDriveBlockingReason(for: room) == "Standort nicht bestätigt.")
        await link.deliver(try flowBoolFrame("/localization/ready", true), on: socket)
        #expect(c.roomDriveBlockingReason(for: room) == reason)
        // 20 cm daneben: fahrbar.
        await link.deliver(try flowPoseFrame(x: 1.0, y: 1.0, yaw: 0.0), on: socket)
        #expect(c.alreadyAtGoalReason(for: room) == nil)
        #expect(c.canDrive(to: room))
        // 10 cm daneben, aber 0,5 rad verdreht: fahrbar (Nav2 dreht noch).
        await link.deliver(try flowPoseFrame(x: 0.9, y: 1.0, yaw: 0.5), on: socket)
        #expect(c.canDrive(to: room))
        // 10 cm daneben, 0,3 rad verdreht: wieder gesperrt.
        await link.deliver(try flowPoseFrame(x: 0.9, y: 1.0, yaw: 0.3), on: socket)
        #expect(c.roomDriveBlockingReason(for: room) == reason)
        // Die Engstelle behält ihren eigenen Grund.
        let tight = try #require(c.displayedRooms.first { $0.id == "room-eng" })
        #expect(c.roomDriveBlockingReason(for: tight) == RoomDrivePolicy.storedGoalTooTightReason)
        #expect(c.alreadyAtGoalReason(for: tight) == nil)

        // Position veraltet (älter als 1,5 s), alles andere frisch: gesperrt
        // (fail-closed), denn ob Amadeus am Ziel steht, ist nicht prüfbar.
        link.now += 1.6
        await link.deliver(try flowBoolFrame("/safety/estop", false), on: socket)
        await link.deliver(try flowBoolFrame("/localization/ready", true), on: socket)
        await link.deliver(try flowMissionFrame("idle"), on: socket)
        #expect(c.robotPoseMarker == .hidden)
        #expect(c.localizationReadyFresh == true && c.estopIsFresh && c.missionStatusIsFresh)
        #expect(c.alreadyAtGoalReason(for: room) == nil)
        #expect(c.roomDriveBlockingReason == "Keine aktuelle Position von Amadeus.")
        #expect(!c.canDrive(to: room))
        let framesBeforeStale = link.sentFrames.count
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestState == .failed("Nicht gesendet: Keine aktuelle Position von Amadeus."))
        await link.settle()
        #expect(link.sentFrames.count == framesBeforeStale)
        // Neue Position fern vom Ziel: wieder fahrbar.
        await link.deliver(try flowPoseFrame(x: 1.1, y: 1.3, yaw: 0.25), on: socket)
        #expect(c.canDrive(to: room))

        c.stop()
        await link.finish()
    }

    // MARK: Räume während einer Raumfahrt (Gegenprüfung 08.12.2026)

    @Test @MainActor
    func roomWritesAreLockedWhileARoomDriveRunsAndDrivingWaitsForAPendingWrite() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        try await link.deliverRoomDriveReady(on: socket)
        let room = try #require(c.displayedRooms.first { $0.id == "room-test" })
        let active: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-test"]
        let driving = RoomDrivePolicy.roomEditLockedWhileDrivingReason
        // Freie Stelle im Testraum, mehr als 50 cm von Wand und Rand.
        let goal = SemanticNavigationGoal(x: 0.8, y: 1.2, yaw: 0.5)
        #expect(c.canEditRooms && c.roomEditDriveLockReason == nil && c.roomEditBlockedReason == nil)

        // „Hinfahren“ offen: Räume gesperrt (die Kartenbindung bleibt gültig).
        c.driveToRoom(id: "room-test")
        #expect(c.roomEditDriveLockReason == driving)
        #expect(c.roomEditBlockedReason == driving)
        #expect(c.canEditRooms)
        // Fahrt läuft: Fahrziel, Raum und Löschen senden nichts, mit Grund.
        await link.deliver(
            try flowMissionFrame("running", active: active, message: "Noch 1.20 m bis zum Raumziel.", progress: 0.4),
            on: socket
        )
        #expect(c.roomEditBlockedReason == driving)
        try c.updateNavigationGoal(roomID: room.id, goal: goal)
        #expect(c.semanticWriteState == .failed(driving))
        #expect(MapWriteFeedback.afterRequest(
            kind: .setGoal, roomName: room.name, observation: c.semanticWriteState.mapWriteObservation, now: link.now
        ).text == "Fahrziel nicht gespeichert: \(driving)")
        c.upsertRoom(room)
        #expect(c.semanticWriteState == .failed(driving))
        c.deleteRoom(id: "room-flur")
        #expect(c.semanticWriteState == .failed(driving))
        await link.settle()
        #expect(link.semanticCommands().isEmpty)
        // Auch mit veraltetem Status bleibt die Sperre (die Fahrt kann laufen).
        link.now += 3
        c.refreshLiveSignals()
        #expect(!c.missionStatusIsFresh)
        #expect(c.roomEditBlockedReason == driving)

        // Fahrt beendet: frei; ein Fahrziel geht wieder genau einmal hinaus.
        try await link.deliverRoomDriveReady(on: socket, mission: "success", active: active)
        #expect(c.roomEditDriveLockReason == nil && c.roomEditBlockedReason == nil)
        try c.updateNavigationGoal(roomID: room.id, goal: goal)
        #expect(c.semanticWriteState.isPending)
        #expect(await eventually { link.semanticCommands().count == 1 })
        // Solange diese Änderung offen ist, startet keine Fahrt: Ihre neue
        // Revision bräche sie sofort wieder ab.
        #expect(c.roomDriveBlockingReason == RoomDrivePolicy.roomWritePendingReason)
        let framesBefore = link.sentFrames.count
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestState == .failed("Nicht gesendet: \(RoomDrivePolicy.roomWritePendingReason)"))
        await link.settle()
        #expect(link.sentFrames.count == framesBefore)

        c.stop()
        await link.finish()
    }

    @Test @MainActor
    func aRoomDriveCutOffByAConnectionLossStaysUnknownUntilTheNextStatus() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        try await link.deliverRoomDriveReady(on: socket)
        let active: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-test"]
        let unknown = RoomDrivePolicy.roomEditLockedUnknownDriveReason
        c.driveToRoom(id: "room-test")
        await link.deliver(
            try flowMissionFrame("running", active: active, message: "Noch 1.20 m bis zum Raumziel.", progress: 0.4),
            on: socket
        )
        #expect(c.interruptedRoomDrive == nil)
        guard case .driving = MapActionBarPolicy.content(flowBarInput(c, now: link.now)) else {
            Issue.record("Erwartet: laufende Fahrt, war \(MapActionBarPolicy.content(flowBarInput(c, now: link.now)))")
            return
        }

        // WLAN weg: aus der Fahrtzeile wird „Verbindung unterbrochen …“, nie
        // „Noch kein Raum“.
        c.urlSession(URLSession.shared, webSocketTask: socket, didCloseWith: .goingAway, reason: nil)
        #expect(await eventually { !c.connectionIsUp })
        #expect(c.missionStatus == nil && !c.roomDriveModeDetected)
        let interrupted = try #require(c.interruptedRoomDrive)
        #expect(interrupted.roomName == "Testraum")
        #expect(!c.roomsAreKnown && c.displayedRooms.isEmpty)
        #expect(c.roomEditDriveLockReason == unknown && c.roomEditBlockedReason == unknown)
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now)) ==
            .driveInterrupted(MapActionBarInterruptedDrive(roomName: "Testraum")))
        // Ohne neue Verbindung bleibt das so, auch nach einer Minute.
        link.now += 60
        c.refreshLiveSignals()
        #expect(c.interruptedRoomDrive == interrupted)

        // Neue Verbindung: bis zum ersten Status unverändert.
        c.retry()
        let reopened = try await link.openLatestSocket(of: c)
        #expect(c.interruptedRoomDrive == interrupted)
        link.now += 1
        c.refreshLiveSignals()
        #expect(c.interruptedRoomDrive == interrupted)
        // Der erste Status: In der Lücke angekommen – gemeldet, Sperre weg.
        await link.deliver(
            try flowMissionFrame("success", active: active, phase: "angekommen", message: "Raumziel erreicht.", progress: 1.0),
            on: reopened
        )
        #expect(c.interruptedRoomDrive == nil)
        let arrived = RoomDriveOutcome(
            roomName: "Testraum", roomID: "room-test", result: .arrived,
            message: "Raumziel erreicht.", finishedAt: link.now
        )
        #expect(c.roomDriveOutcome == arrived)
        #expect(c.roomEditDriveLockReason == nil)

        // Läuft die Fahrt beim Wiederverbinden noch: wieder die Fahrtzeile,
        // kein Ende.
        await link.deliver(try flowMissionFrame("running", active: active), on: reopened)
        c.urlSession(URLSession.shared, webSocketTask: reopened, didCloseWith: .goingAway, reason: nil)
        #expect(await eventually { !c.connectionIsUp })
        #expect(c.interruptedRoomDrive == interrupted)
        c.retry()
        let third = try await link.openLatestSocket(of: c)
        await link.deliver(try flowMissionFrame("running", active: active), on: third)
        #expect(c.interruptedRoomDrive == nil)
        #expect(c.roomDriveOutcome == arrived)
        #expect(c.roomEditDriveLockReason == RoomDrivePolicy.roomEditLockedWhileDrivingReason)

        // Neue Verbindung ganz ohne Missionsstatus (kein Raumfahrt-Betrieb):
        // nach 5 s ab dem Öffnen vergessen, die Sperre fällt.
        c.urlSession(URLSession.shared, webSocketTask: third, didCloseWith: .goingAway, reason: nil)
        #expect(await eventually { !c.connectionIsUp })
        #expect(c.interruptedRoomDrive == interrupted)
        c.retry()
        _ = try await link.openLatestSocket(of: c)
        link.now += 4.9
        c.refreshLiveSignals()
        #expect(c.interruptedRoomDrive == interrupted)
        link.now += 0.2
        c.refreshLiveSignals()
        #expect(c.interruptedRoomDrive == nil)
        #expect(c.roomEditDriveLockReason == nil)

        c.stop()
        await link.finish()
    }

    // MARK: Kartenleiste: Fahrt läuft, Fahrt beendet

    @Test @MainActor
    func roomDriveEndIsReportedOnceAndOnlyWithinOneConnection() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let socket = try await link.connect(c)
        try await link.deliverRoomDriveReady(on: socket)
        let active: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-test"]
        #expect(c.roomDriveOutcome == nil)
        #expect(c.roomDriveRequestNotice == nil)

        // „Hinfahren“: offen, dann angenommen; die Leiste zeigt die Fahrt.
        c.driveToRoom(id: "room-test")
        #expect(c.roomDriveRequestNotice == .waiting("„Hinfahren: Testraum“ gesendet – warte auf Bestätigung …"))
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now)) ==
            .driveRequest(.waiting("„Hinfahren: Testraum“ gesendet – warte auf Bestätigung …")))
        await link.deliver(
            try flowMissionFrame("running", active: active, message: "Noch 1.20 m bis zum Raumziel.", progress: 0.4),
            on: socket
        )
        #expect(c.roomDriveRequestState == .succeeded("Fahrt zu „Testraum“ angenommen."))
        #expect(c.roomDriveRequestNotice == nil)
        #expect(c.roomDriveOutcome == nil)
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now)) == .driving(MapActionBarDrive(
            roomName: "Testraum", message: "Noch 1.20 m bis zum Raumziel.", progress: 0.4,
            isStale: false, canCancel: true, cancel: .none, requestProblem: nil
        )))

        // Angekommen: genau eine Meldung mit der Uhr der App.
        link.now += 0.5
        let success = try flowMissionFrame(
            "success", active: active, phase: "angekommen", message: "Raumziel erreicht.", progress: 1.0
        )
        await link.deliver(success, on: socket)
        let arrived = RoomDriveOutcome(
            roomName: "Testraum", roomID: "room-test", result: .arrived,
            message: "Raumziel erreicht.", finishedAt: link.now
        )
        #expect(c.roomDriveOutcome == arrived)
        // Derselbe Status wieder (alle 0,2 s): keine neue Meldung, alte Zeit.
        link.now += 0.5
        await link.deliver(success, on: socket)
        #expect(c.roomDriveOutcome == arrived)
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now)) == .driveFinished(arrived))
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: arrived.finishedAt.addingTimeInterval(10.01))) ==
            .hint(MapActionBarPolicy.hintRoomDrive))

        // Neue Fahrt, der NOT-AUS beendet sie.
        try await link.deliverRoomDriveReady(on: socket, mission: "success", active: active)
        #expect(c.roomDriveOutcome == arrived)
        c.driveToRoom(id: "room-test")
        await link.deliver(try flowMissionFrame("running", active: active), on: socket)
        link.now += 0.5
        await link.deliver(
            try flowMissionFrame("canceled", active: active, phase: "abgebrochen", message: "NOT-AUS: Raumfahrt beendet."),
            on: socket
        )
        let stopped = try #require(c.roomDriveOutcome)
        #expect(stopped.result == .canceled && stopped.finishedAt == link.now)
        #expect(stopped.text == "Fahrt beendet: NOT-AUS: Raumfahrt beendet.")

        // Neue Verbindung: Ihr erster Status meldet kein Ende, die Meldung bleibt.
        c.retry()
        let reopened = try await link.openLatestSocket(of: c)
        await link.deliver(
            try flowMissionFrame("failed", active: active, phase: "fehler", message: "Nav2-Raumfahrt fehlgeschlagen."),
            on: reopened
        )
        #expect(c.roomDriveOutcome == stopped)
        // Ein Ende auf der neuen Verbindung wird wieder gemeldet.
        await link.deliver(try flowMissionFrame("running", active: active), on: reopened)
        link.now += 0.5
        await link.deliver(
            try flowMissionFrame("failed", active: active, phase: "fehler", message: "Nav2-Raumfahrt fehlgeschlagen."),
            on: reopened
        )
        #expect(c.roomDriveOutcome?.result == .failed)
        #expect(c.roomDriveOutcome?.text == "Fahrt fehlgeschlagen: Nav2-Raumfahrt fehlgeschlagen.")
        #expect(c.roomDriveOutcome?.finishedAt == link.now)

        c.stop()
        await link.finish()
    }

    // MARK: Kartenleiste: Fahrziel „Hier, wo Amadeus steht“

    @Test @MainActor
    func goalSetWhereAmadeusStandsIsSentOnceConfirmedAndThenBlocksDriving() async throws {
        let link = FakeMapLink()
        let c = RobotMapController(seam: link.makeSeam())
        defer { c.stop() }
        let map = try FlowMap()
        let socket = try await link.connect(c)
        try await link.deliverRoomDriveReady(on: socket)
        let room = try #require(c.displayedRooms.first { $0.id == "room-test" })
        #expect(c.canDrive(to: room))

        // „Hier, wo Amadeus steht“: frische, bestätigte Position.
        guard case let .available(x, y, yaw, confirmed) = c.navigationGoalFromRobotPose() else {
            Issue.record("Position erwartet, war \(c.navigationGoalFromRobotPose())")
            return
        }
        #expect(confirmed)
        #expect(abs(x - 1.1) < 1e-9 && abs(y - 1.3) < 1e-9 && abs(yaw - 0.25) < 1e-9)
        let goal = try c.validatedNavigationGoal(x: x, y: y, yaw: yaw, roomPolygon: room.polygon)
        try c.updateNavigationGoal(roomID: room.id, goal: goal)
        var feedback = MapWriteFeedback.afterRequest(
            kind: .setGoal,
            roomName: room.name,
            observation: c.semanticWriteState.mapWriteObservation,
            now: link.now
        )
        #expect(feedback.isSaving)
        #expect(feedback.text == "Fahrziel für „Testraum“ wird gespeichert …")
        #expect(MapActionBarPolicy.content(flowBarInput(c, now: link.now, selected: room, feedback: feedback)) ==
            .writing(feedback))

        // Genau ein upsert_room mit dem neuen Ziel; solange offen, kein zweites.
        #expect(await eventually { link.semanticCommands().count == 1 })
        let command = try #require(link.semanticCommands().first)
        #expect(command["command"] as? String == "upsert_room")
        let payload = try #require(command["room"] as? [String: Any])
        #expect(payload["id"] as? String == "room-test")
        let sentGoal = try #require(payload["navigation_goal"] as? [String: Any])
        #expect(sentGoal["x"] as? Double == goal.x)
        #expect(sentGoal["y"] as? Double == goal.y)
        #expect(sentGoal["yaw"] as? Double == goal.yaw)
        let requestID = try #require(command["request_id"] as? String)
        #expect(!c.canEditRooms)
        #expect(throws: NavigationGoalProblem.roomUnavailable) {
            try c.updateNavigationGoal(roomID: room.id, goal: goal)
        }
        await link.settle()
        #expect(link.semanticCommands().count == 1)

        // Bestätigung des Raumspeichers: gespeichert.
        link.now += 0.3
        await link.deliver(
            try flowSemanticFrame(
                mapRef: map.mapRef,
                revision: 4,
                rooms: [
                    FlowMap.testRoom(goal: ["x": goal.x, "y": goal.y, "yaw": goal.yaw]),
                    FlowMap.engRoom,
                    FlowMap.flurRoom
                ],
                requestID: requestID,
                event: "room_updated",
                message: "Raum gespeichert"
            ),
            on: socket
        )
        #expect(c.semanticWriteState == .succeeded("Raum gespeichert"))
        feedback = try #require(feedback.observing(c.semanticWriteState.mapWriteObservation, now: link.now))
        #expect(feedback.phase == .succeeded(at: link.now))
        #expect(feedback.text == "Fahrziel für „Testraum“ gespeichert")

        // Amadeus steht genau dort: „Hinfahren“ gesperrt, mit Grund.
        let updated = try #require(c.displayedRooms.first { $0.id == "room-test" })
        let stored = try #require(updated.navigationGoal)
        #expect(abs(stored.x - goal.x) < 1e-12 && abs(stored.y - goal.y) < 1e-12)
        #expect(abs(stored.yaw - goal.yaw) < 1e-12)
        let reason = "Amadeus steht schon am Fahrziel von „Testraum“."
        #expect(c.roomDriveBlockingReason(for: updated) == reason)
        #expect(!c.canDrive(to: updated))
        // Leiste: 5 s das Ergebnis, danach der Raum mit gesperrtem „Hinfahren“.
        #expect(MapActionBarPolicy.content(
            flowBarInput(c, now: link.now.addingTimeInterval(5), selected: updated, feedback: feedback)
        ) == .writeResult(feedback))
        #expect(MapActionBarPolicy.content(
            flowBarInput(c, now: link.now.addingTimeInterval(5.01), selected: updated, feedback: feedback)
        ) == .room(MapActionBarRoom(
            roomID: "room-test", roomName: "Testraum", goal: .stored,
            goalChoicesOpen: false, editBlockedReason: nil, drive: .blocked(reason)
        )))

        c.stop()
        await link.finish()
    }

    @Test
    func writeStatesMapToTheBarObservation() {
        #expect(SemanticMapWriteState.idle.mapWriteObservation == .idle)
        #expect(SemanticMapWriteState.pending("Raum wird gespeichert …").mapWriteObservation == .pending)
        #expect(SemanticMapWriteState.succeeded("Raum gespeichert").mapWriteObservation == .succeeded)
        #expect(SemanticMapWriteState.failed("Abgelehnt.").mapWriteObservation == .failed("Abgelehnt."))
        #expect(SemanticMapWriteState.revisionConflict("Revision alt.").mapWriteObservation == .failed("Revision alt."))
        #expect(SemanticMapWriteState.statusUnknown("Keine Bestätigung.").mapWriteObservation ==
            .unknown("Keine Bestätigung."))
    }
}

// MARK: - Gegenstelle der Prüfnaht

/// Hält gesendete Frames, Eingänge je Socket und eine stellbare Uhr. Ein
/// Frame gilt als verarbeitet, wenn die Empfangsschleife des Controllers
/// wieder auf den nächsten wartet. Auch `TextOrderMapFlowTests` nutzt sie.
@MainActor
final class FakeMapLink {
    var now = Date(timeIntervalSinceReferenceDate: 800_000_000)
    private(set) var sentFrames: [String] = []
    /// Solange gesetzt, scheitert das Senden (Funkloch).
    var sendError: Error?
    private(set) var sockets: [URLSessionWebSocketTask] = []
    private var inbox: [(key: ObjectIdentifier, text: String)] = []
    private var waiters: [(
        key: ObjectIdentifier,
        continuation: CheckedContinuation<URLSessionWebSocketTask.Message, Error>
    )] = []
    private let storeDirectory = FileManager.default.temporaryDirectory
        .appendingPathComponent("robotmap-flow-\(UUID().uuidString)", isDirectory: true)

    func makeSeam() -> RobotMapControllerSeam {
        var seam = RobotMapControllerSeam()
        // Die Offline-Karte der App bleibt unberührt.
        seam.snapshotStore = RobotMapSnapshotStore(
            fileURL: storeDirectory.appendingPathComponent("last-robot-map.plist")
        )
        seam.startSocket = { [weak self] task in
            self?.sockets.append(task)
        }
        seam.send = { [weak self] _, text in
            if let error = self?.sendError { throw error }
            self?.sentFrames.append(text)
        }
        seam.receive = { [weak self] task in
            guard let self else { throw CancellationError() }
            return try await self.nextMessage(on: ObjectIdentifier(task))
        }
        seam.now = { [weak self] in
            self?.now ?? Date()
        }
        return seam
    }

    func count(_ frame: String) -> Int {
        sentFrames.filter { $0 == frame }.count
    }

    /// Öffnet die Verbindung wie die App und lädt Karte, Kartenmanager und
    /// Raumbeschriftung; danach ist die Karte live.
    func connect(_ c: RobotMapController) async throws -> URLSessionWebSocketTask {
        c.start(bridgeURL: "ws://127.0.0.1:9/")
        #expect(c.streamState == .connecting)
        let socket = try await openLatestSocket(of: c)
        let setup = try MapRosbridgeProtocol.connectionSetupFrames()
        #expect(await eventually { self.sentFrames == setup })

        let map = try FlowMap()
        await deliver(map.mapFrame, on: socket)
        #expect(await eventually { c.streamState == .live })
        await deliver(map.managerFrame, on: socket)
        await deliver(map.semanticFrame, on: socket)
        #expect(c.displayedRooms.map(\.id) == ["room-test", "room-eng", "room-flur"])
        #expect(c.lastProtocolError == nil)
        return socket
    }

    /// Meldet den zuletzt angelegten Socket als geöffnet (wie URLSession).
    func openLatestSocket(of c: RobotMapController) async throws -> URLSessionWebSocketTask {
        let socket = try #require(sockets.last)
        c.urlSession(URLSession.shared, webSocketTask: socket, didOpenWithProtocol: nil)
        #expect(await eventually { c.streamState == .waitingForMap })
        return socket
    }

    /// NOT-AUS frei, Standort bestätigt, Position im Testraum, Missionsstatus.
    /// Die Vorgabe-Position liegt 42 cm neben dem Fahrziel von „Testraum“
    /// (0,8 | 1,0): Amadeus steht dort nicht schon am Ziel.
    func deliverRoomDriveReady(
        on socket: URLSessionWebSocketTask,
        mission state: String = "idle",
        active: [String: Any] = [:],
        pose: (x: Double, y: Double, yaw: Double) = (1.1, 1.3, 0.25)
    ) async throws {
        await deliver(try flowBoolFrame("/safety/estop", false), on: socket)
        await deliver(try flowBoolFrame("/localization/ready", true), on: socket)
        await deliver(try flowPoseFrame(x: pose.x, y: pose.y, yaw: pose.yaw), on: socket)
        await deliver(try flowMissionFrame(state, active: active), on: socket)
    }

    /// Befehle an den Raumspeicher (innerer JSON-Text der Frames auf
    /// `/semantic_map/command_json`), in Sendereihenfolge.
    func semanticCommands() -> [[String: Any]] {
        sentFrames.compactMap { frame in
            guard let outer = try? flowObject(frame),
                  outer["topic"] as? String == "/semantic_map/command_json",
                  let message = outer["msg"] as? [String: Any],
                  let text = message["data"] as? String else {
                return nil
            }
            return try? flowObject(text)
        }
    }

    /// Gibt dem Controller einen Frame auf `socket` und wartet, bis er
    /// verarbeitet ist.
    func deliver(_ text: String, on socket: URLSessionWebSocketTask) async {
        let key = ObjectIdentifier(socket)
        inbox.append((key, text))
        handOutIfAwaited(key)
        let processed = await eventually {
            !self.inbox.contains { $0.key == key } && self.waiters.contains { $0.key == key }
        }
        #expect(processed, "Frame wurde nicht verarbeitet: \(text.prefix(80))")
    }

    /// Lässt offene Sende-Aufgaben laufen, bevor gezählt wird.
    func settle() async {
        try? await Task.sleep(nanoseconds: 60_000_000)
    }

    /// Entfernt die Ablage, nachdem ihr letztes Speichern gelaufen ist.
    func finish() async {
        await settle()
        try? FileManager.default.removeItem(at: storeDirectory)
    }

    private func nextMessage(on key: ObjectIdentifier) async throws -> URLSessionWebSocketTask.Message {
        if let index = inbox.firstIndex(where: { $0.key == key }) {
            return .string(inbox.remove(at: index).text)
        }
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                waiters.append((key, continuation))
            }
        } onCancel: {
            Task { @MainActor in self.cancelWaiters(for: key) }
        }
    }

    private func handOutIfAwaited(_ key: ObjectIdentifier) {
        guard let waiter = waiters.firstIndex(where: { $0.key == key }),
              let message = inbox.firstIndex(where: { $0.key == key }) else { return }
        let continuation = waiters.remove(at: waiter).continuation
        let text = inbox.remove(at: message).text
        continuation.resume(returning: .string(text))
    }

    private func cancelWaiters(for key: ObjectIdentifier) {
        let cancelled = waiters.filter { $0.key == key }
        waiters.removeAll { $0.key == key }
        for waiter in cancelled {
            waiter.continuation.resume(throwing: CancellationError())
        }
    }
}

// MARK: - Testdaten

/// Synthetische Karte 3 m × 2 m (5 cm) mit einer Wandzelle bei
/// x 2,70…2,75 m, y 1,00…1,05 m und drei Räumen: „Testraum“ (Fahrziel frei),
/// „Engstelle“ (Fahrziel 45 cm vor der Wand: mit 50 cm zu eng) und „Flur“
/// ohne Fahrziel.
struct FlowMap {
    let mapFrame: String
    let managerFrame: String
    let semanticFrame: String
    /// Kartenbezug der Raumbeschriftung (für Bestätigungen in Tests).
    let mapRef: [String: Any]

    init() throws {
        var cells = [Int](repeating: 0, count: 60 * 40)
        cells[20 * 60 + 54] = 100
        let snapshot = try RobotMapSnapshot(
            width: 60,
            height: 40,
            resolution: 0.05,
            origin: RobotMapOrigin(
                positionX: 0, positionY: 0, positionZ: 0,
                orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1
            ),
            frameID: "map",
            cells: cells
        )
        let fingerprint = snapshot.contentFingerprint
        let origin: [String: Any] = [
            "position": ["x": 0.0, "y": 0.0, "z": 0.0],
            "orientation": ["x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0]
        ]
        mapFrame = try flowJSON([
            "op": "publish", "topic": "/map",
            "msg": [
                "header": ["stamp": ["sec": 1, "nanosec": 0], "frame_id": "map"],
                "info": ["resolution": 0.05, "width": 60, "height": 40, "origin": origin],
                "data": cells
            ]
        ])
        let summary: [String: Any] = [
            "width": 60, "height": 40, "resolution": 0.05, "frame_id": "map",
            "origin": origin, "fingerprint": fingerprint
        ]
        managerFrame = try flowStringFrame("/robot_map_manager/status_json", [
            "schema_version": 1, "event": "status", "ok": true, "request_id": NSNull(),
            "message": "Kartenmanager bereit",
            "map": ["snapshot_available": true, "summary": summary],
            "storage": ["last_saved": NSNull()]
        ])
        var mapRef = summary
        mapRef["name"] = "wohnung"
        mapRef["version"] = "20260101T000000000000Z-\(fingerprint.prefix(12))"
        self.mapRef = mapRef
        semanticFrame = try flowSemanticFrame(
            mapRef: mapRef,
            revision: 3,
            rooms: [
                FlowMap.testRoom(goal: ["x": 0.8, "y": 1.0, "yaw": 0.0]),
                FlowMap.engRoom,
                FlowMap.flurRoom
            ],
            requestID: nil,
            event: "snapshot",
            message: "Semantische Karte bereit"
        )
    }

    /// „Testraum“ mit dem Fahrziel `goal` (x, y, yaw).
    static func testRoom(goal: [String: Double]) -> [String: Any] {
        [
            "id": "room-test", "name": "Testraum", "color": "#4FB3A5",
            "polygon": [
                ["x": 0.2, "y": 0.2], ["x": 1.4, "y": 0.2],
                ["x": 1.4, "y": 1.8], ["x": 0.2, "y": 1.8]
            ],
            "navigation_goal": goal
        ]
    }

    static var flurRoom: [String: Any] {
        [
            "id": "room-flur", "name": "Flur",
            "polygon": [
                ["x": 0.05, "y": 0.05], ["x": 0.15, "y": 0.05],
                ["x": 0.15, "y": 0.15], ["x": 0.05, "y": 0.15]
            ]
        ]
    }

    static var engRoom: [String: Any] {
        [
            "id": "room-eng", "name": "Engstelle", "color": "#F2B84B",
            "polygon": [
                ["x": 1.6, "y": 0.2], ["x": 2.9, "y": 0.2],
                ["x": 2.9, "y": 1.8], ["x": 1.6, "y": 1.8]
            ],
            "navigation_goal": ["x": 2.25, "y": 1.0, "yaw": 0.0]
        ]
    }
}

/// Status des Raumspeichers (`/semantic_map/status_json`) für diese Karte.
private func flowSemanticFrame(
    mapRef: [String: Any],
    revision: Int,
    rooms: [[String: Any]],
    requestID: String?,
    event: String,
    message: String
) throws -> String {
    try flowStringFrame("/semantic_map/status_json", [
        "schema_version": 1, "event": event, "ok": true,
        "request_id": requestID.map { $0 as Any } ?? NSNull(),
        "message": message,
        "semantic_map": [
            "map_ref": mapRef, "revision": revision, "editable": true,
            "rooms": rooms
        ]
    ])
}

func flowJSON(_ object: Any) throws -> String {
    let data = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys])
    return String(decoding: data, as: UTF8.self)
}

private func flowStringFrame(_ topic: String, _ inner: [String: Any]) throws -> String {
    try flowJSON(["op": "publish", "topic": topic, "msg": ["data": try flowJSON(inner)]])
}

func flowBoolFrame(_ topic: String, _ value: Bool) throws -> String {
    try flowJSON(["op": "publish", "topic": topic, "msg": ["data": value]])
}

func flowPoseFrame(x: Double, y: Double, yaw: Double) throws -> String {
    try flowJSON([
        "op": "publish", "topic": "/robot_map_manager/robot_pose",
        "msg": [
            "header": ["stamp": ["sec": 1, "nanosec": 2], "frame_id": "map"],
            "pose": [
                "position": ["x": x, "y": y, "z": 0.0],
                "orientation": ["x": 0.0, "y": 0.0, "z": sin(yaw / 2), "w": cos(yaw / 2)]
            ]
        ]
    ])
}

private func flowObject(_ text: String) throws -> [String: Any] {
    let object = try JSONSerialization.jsonObject(with: Data(text.utf8))
    guard let dictionary = object as? [String: Any] else {
        throw CocoaError(.coderReadCorrupt)
    }
    return dictionary
}

func flowMissionFrame(
    _ state: String,
    active: [String: Any] = [:],
    rejection: String = "",
    cancelPending: Bool = false,
    phase: String? = nil,
    message: String? = nil,
    progress: Double = 0.0
) throws -> String {
    try flowStringFrame("/mission_manager/status_json", [
        "state": state,
        "phase": phase ?? (state == "running" ? "fahre_zum_raum" : "bereit"),
        "message": message ?? (state == "running" ? "Phase: fahre_zum_raum" : "Bereit"),
        "progress": progress, "active_command": active, "rooms": ["Testraum"],
        "pick_and_place_rooms": [], "targets": [], "objects": [],
        "offboard_available": NSNull(), "cancel_pending": cancelPending,
        "last_rejection": rejection, "time": 1_765_000_000.25
    ])
}

/// Was der Reiter „Karte“ zeigen würde, mit der Kartenverbindung des
/// Controllers und einer angenommenen Steuerverbindung.
@MainActor
private func flowPresentation(
    _ c: RobotMapController,
    controlCanSend: Bool
) -> MapEmergencyStopPresentation {
    MapEmergencyStopPolicy.presentation(
        mapCanSend: c.canSendEmergencyRequest,
        controlCanSend: controlCanSend,
        mapReceiverSeen: c.estopReceiverSeen,
        controlReceiverSeen: controlCanSend
    )
}

/// Was die Kartenleiste aus dem Controller liest – dieselbe Zuordnung wie
/// `RobotMapView.mapActionBarInput` (ohne Raumeditor).
@MainActor
private func flowBarInput(
    _ c: RobotMapController,
    now: Date,
    selected: SemanticRoom? = nil,
    feedback: MapWriteFeedback? = nil
) -> MapActionBarInput {
    MapActionBarInput(
        now: now,
        roomDriveMode: c.roomDriveModeDetected,
        missionStatus: c.missionStatus,
        missionStatusIsFresh: c.missionStatusIsFresh,
        canCancelDrive: c.canCancelRoomDrive,
        cancelRequestPending: c.roomDriveSignals.cancelRequestPending,
        driveRequest: c.roomDriveRequestNotice,
        driveOutcome: c.roomDriveOutcome,
        interruptedDrive: c.interruptedRoomDrive,
        writeFeedback: feedback,
        roomsKnown: c.roomsAreKnown,
        hasRooms: !c.displayedRooms.isEmpty,
        selectedRoom: selected,
        selectedRoomGoalIssue: selected.flatMap { c.storedGoalIssue(for: $0) },
        selectedRoomDriveBlockingReason: selected.flatMap { c.roomDriveBlockingReason(for: $0) },
        roomEditBlockedReason: c.roomEditBlockedReason
    )
}

/// Wartet (höchstens `timeout` Sekunden Echtzeit), bis `condition` gilt.
@MainActor
private func eventually(
    _ timeout: TimeInterval = 5,
    _ condition: () -> Bool
) async -> Bool {
    let deadline = Date().addingTimeInterval(timeout)
    while !condition() {
        if Date() >= deadline { return false }
        try? await Task.sleep(nanoseconds: 2_000_000)
    }
    return true
}
