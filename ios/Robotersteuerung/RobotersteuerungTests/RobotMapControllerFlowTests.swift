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

        // Gespeichertes Fahrziel zu eng für 60 cm: gesperrt, nichts gesendet.
        let tight = try #require(c.displayedRooms.first { $0.id == "room-eng" })
        #expect(c.storedGoalIssue(for: tight) == "Fahrziel zu eng (mindestens 60 cm frei) – bitte neu setzen")
        #expect(c.roomDriveBlockingReason == nil)
        #expect(!c.canDrive(to: tight))
        #expect(c.roomsWithNavigationGoal.map(\.id) == ["room-test", "room-eng"])
        let framesBefore = link.sentFrames.count
        c.driveToRoom(id: "room-eng")
        #expect(c.roomDriveRequestState ==
            .failed("Nicht gesendet: Fahrziel zu eng (mindestens 60 cm frei) – bitte neu setzen"))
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
        // gezählt ab dem Öffnen.
        link.now += 4.5
        c.refreshLiveSignals()
        #expect(c.estopReceiverSeen)
        link.now += 0.7
        c.refreshLiveSignals()
        #expect(!c.estopReceiverSeen)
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
}

// MARK: - Gegenstelle der Prüfnaht

/// Hält gesendete Frames, Eingänge je Socket und eine stellbare Uhr. Ein
/// Frame gilt als verarbeitet, wenn die Empfangsschleife des Controllers
/// wieder auf den nächsten wartet.
@MainActor
private final class FakeMapLink {
    var now = Date(timeIntervalSinceReferenceDate: 800_000_000)
    private(set) var sentFrames: [String] = []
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
    func deliverRoomDriveReady(
        on socket: URLSessionWebSocketTask,
        mission state: String = "idle",
        active: [String: Any] = [:]
    ) async throws {
        await deliver(try flowBoolFrame("/safety/estop", false), on: socket)
        await deliver(try flowBoolFrame("/localization/ready", true), on: socket)
        await deliver(try flowPoseFrame(x: 0.8, y: 1.0, yaw: 0.25), on: socket)
        await deliver(try flowMissionFrame(state, active: active), on: socket)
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
/// „Engstelle“ (Fahrziel 50 cm vor der Wand: mit 45 cm gültig, mit 60 cm zu
/// eng) und „Flur“ ohne Fahrziel.
private struct FlowMap {
    let mapFrame: String
    let managerFrame: String
    let semanticFrame: String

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
        semanticFrame = try flowStringFrame("/semantic_map/status_json", [
            "schema_version": 1, "event": "snapshot", "ok": true, "request_id": NSNull(),
            "message": "Semantische Karte bereit",
            "semantic_map": [
                "map_ref": mapRef, "revision": 3, "editable": true,
                "rooms": [
                    [
                        "id": "room-test", "name": "Testraum", "color": "#4FB3A5",
                        "polygon": [
                            ["x": 0.2, "y": 0.2], ["x": 1.4, "y": 0.2],
                            ["x": 1.4, "y": 1.8], ["x": 0.2, "y": 1.8]
                        ],
                        "navigation_goal": ["x": 0.8, "y": 1.0, "yaw": 0.0]
                    ],
                    [
                        "id": "room-eng", "name": "Engstelle", "color": "#F2B84B",
                        "polygon": [
                            ["x": 1.6, "y": 0.2], ["x": 2.9, "y": 0.2],
                            ["x": 2.9, "y": 1.8], ["x": 1.6, "y": 1.8]
                        ],
                        "navigation_goal": ["x": 2.2, "y": 1.0, "yaw": 0.0]
                    ],
                    [
                        "id": "room-flur", "name": "Flur",
                        "polygon": [
                            ["x": 0.05, "y": 0.05], ["x": 0.15, "y": 0.05],
                            ["x": 0.15, "y": 0.15], ["x": 0.05, "y": 0.15]
                        ]
                    ]
                ]
            ]
        ])
    }
}

private func flowJSON(_ object: Any) throws -> String {
    let data = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys])
    return String(decoding: data, as: UTF8.self)
}

private func flowStringFrame(_ topic: String, _ inner: [String: Any]) throws -> String {
    try flowJSON(["op": "publish", "topic": topic, "msg": ["data": try flowJSON(inner)]])
}

private func flowBoolFrame(_ topic: String, _ value: Bool) throws -> String {
    try flowJSON(["op": "publish", "topic": topic, "msg": ["data": value]])
}

private func flowPoseFrame(x: Double, y: Double, yaw: Double) throws -> String {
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

private func flowMissionFrame(
    _ state: String,
    active: [String: Any] = [:],
    rejection: String = "",
    cancelPending: Bool = false
) throws -> String {
    try flowStringFrame("/mission_manager/status_json", [
        "state": state,
        "phase": state == "running" ? "fahre_zum_raum" : "bereit",
        "message": state == "running" ? "Phase: fahre_zum_raum" : "Bereit",
        "progress": 0.0, "active_command": active, "rooms": ["Testraum"],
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
