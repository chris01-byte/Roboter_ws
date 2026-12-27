import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import Testing
@testable import Robotersteuerung

// Auftrag in Worten mit dem echten RobotMapController und gespieltem
// Auftragsdienst: Was geht wirklich an Amadeus, und wie oft? Gezählt wird an
// derselben Prüfnaht wie in `RobotMapControllerFlowTests`.
//
// Läuft im iOS-Test-Target (Xcode); das Package.swift dieses Ordners baut den
// Karten-Controller nicht mit und lässt die Datei aus.

@Suite(.serialized)
@MainActor
struct TextOrderMapFlowTests {
    // MARK: Fahren

    @Test
    func aConfirmedProposalSendsTheSameSingleFrameAsHinfahren() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let room = try #require(map.displayedRooms.first { $0.id == "room-test" })
        let goFrame = try MapRosbridgeProtocol.goToRoomFrame(room: room)
        let framesBefore = link.sentFrames.count

        order.submit("Fahr in den Testraum")
        #expect(await eventually { order.flow.currentRoomID == "room-test" })
        // Die KI sieht nur Räume mit Fahrziel, ohne Koordinaten, und keinen
        // Standort, wenn der Punkt in keinem dieser Räume liegt.
        let rooms = try #require(setup.service.lastBody["raeume"] as? [[String: String]])
        #expect(rooms == [
            ["id": "room-test", "name": "Testraum"], ["id": "room-eng", "name": "Engstelle"]
        ])
        let location = try #require(setup.service.lastBody["standort"] as? [String: Any])
        #expect(location["raum_id"] is NSNull && location["bestaetigt"] as? Bool == false)

        // Zeit und frische Signale allein senden nichts.
        try await setup.tick(3)
        await link.settle()
        #expect(link.sentFrames.count == framesBefore)

        // „Fahren“, mehrfach getippt: genau ein Raumauftrag, derselbe Rahmen.
        order.confirm()
        order.confirm()
        #expect(map.roomDriveRequestState == .pending(.drive(roomName: "Testraum")))
        order.confirm()
        await link.settle()
        #expect(link.count(goFrame) == 1)
        #expect(link.sentFrames.count == framesBefore + 1)
        guard case .driveRequested = order.flow.phase else {
            Issue.record("Bestätigung sollte ausstehen, war \(order.flow.phase)")
            return
        }

        // Annahme und Fahrt kommen über den Missionsstatus.
        try await setup.mission("running")
        #expect(await eventually { if case .driving = order.flow.phase { return true }; return false })
        #expect(map.roomDriveRequestState == .succeeded("Fahrt zu „Testraum“ angenommen."))

        // Angekommen: Amadeus steht bestätigt im Testraum; die KI wird genau
        // einmal gefragt und meldet „fertig“.
        setup.service.decide = { _ in ["art": "fertig", "text": "Angekommen."] }
        await link.deliver(try flowPoseFrame(x: 0.8, y: 1.0, yaw: 0), on: setup.socket)
        try await setup.mission("success", message: "Raumziel erreicht.")
        #expect(await eventually { order.flow.phase == .ended(.finished("Angekommen.")) })
        let next = try #require(setup.service.lastBody["standort"] as? [String: Any])
        #expect(next["raum_id"] as? String == "room-test" && next["bestaetigt"] as? Bool == true)
        let history = try #require(setup.service.lastBody["verlauf"] as? [[String: Any]])
        #expect(history.count == 1)
        #expect(history[0]["ergebnis"] as? String == "angekommen")
        #expect(history[0]["meldung"] as? String == "Raumziel erreicht.")
        try await setup.tick(1)
        await link.settle()
        #expect(setup.service.log.count == 4)
        #expect(link.sentFrames.count == framesBefore + 1)
    }

    @Test
    func theLockOfTheMapControllerHoldsForProposals() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let framesBefore = link.sentFrames.count
        // Fahrziel zu eng: dieselbe Prüfung wie „Hinfahren“ zu diesem Raum.
        setup.service.decide = { _ in ["art": "fahre", "raum_id": "room-eng", "text": ""] }
        order.submit("Fahr zur Engstelle")
        #expect(await eventually { order.flow.currentRoomID == "room-eng" })
        try await setup.tick(2)
        let reason = RoomDrivePolicy.storedGoalTooTightReason
        #expect(map.textOrderBlockingReason(roomID: "room-eng") == reason)
        order.confirm()
        #expect(setup.proposalProblem == "Nicht gesendet: \(reason)")
        order.decline()

        // Raum ohne Fahrziel und unbekannter Raum: kein Vorschlag.
        for roomID in ["room-flur", "room-fremd"] {
            setup.service.decide = { _ in ["art": "fahre", "raum_id": roomID, "text": ""] }
            order.submit("Fahr in den Flur")
            #expect(await eventually { !order.flow.isActive })
            guard case .ended(.service(.unusableAnswer)) = order.flow.phase else {
                Issue.record("\(roomID): unbrauchbar erwartet, war \(order.flow.phase)")
                continue
            }
        }

        // Standort nicht mehr bestätigt: gesperrt, bis er es wieder ist.
        setup.service.decide = { _ in ["art": "fahre", "raum_id": "room-test", "text": ""] }
        order.submit("Fahr in den Testraum")
        #expect(await eventually { order.flow.currentRoomID == "room-test" })
        try await setup.tick(2)
        await link.deliver(try flowBoolFrame("/localization/ready", false), on: setup.socket)
        order.confirm()
        #expect(setup.proposalProblem == "Nicht gesendet: Standort nicht bestätigt.")
        // Ohne Standort beginnt auch kein neuer Auftrag.
        #expect(TextOrderPolicy.startBlockingReason(map.textOrderSituation) == "Standort nicht bestätigt.")
        await link.deliver(try flowBoolFrame("/localization/ready", true), on: setup.socket)
        await link.settle()
        #expect(link.sentFrames.count == framesBefore)
    }

    // MARK: Abbrechen

    @Test
    func cancelingInTheBarEndsTheOrder() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let cancelFrame = try MapRosbridgeProtocol.cancelMissionFrame()
        try await setup.startDriving()

        // „Fahrt abbrechen“ in der Kartenleiste, wie heute.
        map.cancelRoomDrive()
        try await setup.mission("canceled", message: "Raumfahrt abgebrochen.")
        #expect(await eventually {
            order.flow.phase == .ended(.driveStopped(arrived: false, message: "Raumfahrt abgebrochen."))
        })
        await link.settle()
        #expect(link.count(cancelFrame) == 1)
        #expect(setup.service.log.count == 2, "Nach dem Abbruch wird die KI nicht gefragt")
    }

    @Test
    func endingTheOrderDuringTheDriveSendsOneCancel() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let cancelFrame = try MapRosbridgeProtocol.cancelMissionFrame()
        try await setup.startDriving()
        order.endOrder()
        order.endOrder()
        #expect(order.flow.phase == .ended(.byUser(stopsDrive: true)))
        #expect(map.roomDriveRequestState == .pending(.cancel))
        await link.settle()
        #expect(link.count(cancelFrame) == 1)
        // Danach wieder von Hand: „Hinfahren“ geht wie immer.
        try await setup.mission("canceled", message: "Raumfahrt abgebrochen.")
        try await setup.tick(1)
        let room = try #require(map.displayedRooms.first { $0.id == "room-test" })
        #expect(map.canDrive(to: room))
        #expect(order.flow.phase == .ended(.byUser(stopsDrive: true)))
    }

    /// „Fahrt abbrechen“ in der Leiste klappt nicht, Amadeus fährt weiter:
    /// „Auftrag beenden“ in der Karte sendet dann noch einen Abbruch, und die
    /// Karte behauptet vorher nicht, er sei unterwegs.
    @Test(arguments: FailedCancel.allCases)
    func afterAFailedCancelEndingTheOrderCancelsAgain(failure: FailedCancel) async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let cancelFrame = try MapRosbridgeProtocol.cancelMissionFrame()
        try await setup.startDriving()

        var sent = 1
        switch failure {
        case .sending:
            // Funkloch: Der Abbruch verlässt das iPhone nicht.
            link.sendError = URLError(.timedOut)
            map.cancelRoomDrive()
            await link.settle()
            link.sendError = nil
            sent = 0
        case .unconfirmed:
            map.cancelRoomDrive()
            await link.settle()
            try await setup.tick(2.6)
        case .refusedByNav2:
            map.cancelRoomDrive()
            await link.settle()
            await link.deliver(
                try flowMissionFrame("running", active: Setup.command, cancelPending: true), on: setup.socket
            )
            #expect(setup.card.endButton?.title == "Auftrag beenden")
        }
        // Amadeus meldet weiter „läuft“, ohne Abbruch.
        try await setup.mission("running")
        await link.settle()
        #expect(link.count(cancelFrame) == sent)
        #expect(map.canCancelRoomDrive)
        #expect(setup.card.stage == .driving(
            "Der Abbruch hat nicht geklappt. Der Auftrag endet trotzdem mit dieser Fahrt."
        ))
        #expect(setup.card.endButton?.title == "Anhalten und Auftrag beenden")

        order.endOrder()
        order.endOrder()
        await link.settle()
        #expect(link.count(cancelFrame) == sent + 1)
        #expect(order.flow.phase == .ended(.byUser(stopsDrive: true)))
    }

    // MARK: NOT-AUS, Verbindung, andere Fahrt

    @Test
    func emergencyStopEndsTheOrderAndNothingIsReleasedOrRepeated() async throws {
        let setup = try await Setup()
        let (order, link) = (setup.order, setup.link)
        defer { setup.close() }
        try await setup.startDriving()
        let framesBefore = link.sentFrames.count
        await link.deliver(try flowBoolFrame("/safety/estop", true), on: setup.socket)
        #expect(await eventually { order.flow.phase == .ended(.emergencyStop) })
        // Amadeus beendet die Fahrt; danach wird freigegeben (von Hand).
        try await setup.mission("canceled", message: "NOT-AUS hat die Raumfahrt beendet.")
        await link.deliver(try flowBoolFrame("/safety/estop", false), on: setup.socket)
        try await setup.tick(3)
        await link.settle()
        #expect(order.flow.phase == .ended(.emergencyStop))
        #expect(link.sentFrames.count == framesBefore, "Kein Abbruch, keine Freigabe, keine Fahrt")
        #expect(setup.service.log.count == 2)
    }

    @Test
    func aLostConnectionEndsTheOrderAndNothingResumes() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let room = try #require(map.displayedRooms.first { $0.id == "room-test" })
        let goFrame = try MapRosbridgeProtocol.goToRoomFrame(room: room)
        try await setup.startDriving()
        map.urlSession(URLSession.shared, webSocketTask: setup.socket, didCloseWith: .goingAway, reason: nil)
        #expect(await eventually { order.flow.phase == .ended(.connectionLost(whileDriving: true)) })
        #expect(map.interruptedRoomDrive?.roomName == "Testraum")

        // Neue Verbindung, die Fahrt ist inzwischen zu Ende: keine Frage,
        // keine Fahrt.
        map.retry()
        let reopened = try await link.openLatestSocket(of: map)
        await link.deliver(
            try flowMissionFrame("success", active: Setup.command, message: "Raumziel erreicht."), on: reopened
        )
        await link.settle()
        #expect(map.roomDriveOutcome?.result == .arrived)
        #expect(order.flow.phase == .ended(.connectionLost(whileDriving: true)))
        #expect(link.count(goFrame) == 1 && setup.service.log.count == 2)
    }

    @Test
    func hinfahrenByHandEndsAWaitingOrder() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let room = try #require(map.displayedRooms.first { $0.id == "room-test" })
        let goFrame = try MapRosbridgeProtocol.goToRoomFrame(room: room)
        order.submit("Fahr in den Testraum")
        #expect(await eventually { order.flow.currentRoomID == "room-test" })
        try await setup.tick(2)
        // „Hinfahren“ von Hand, und im selben Augenblick „Fahren“ in der Karte.
        map.driveToRoom(id: "room-test")
        order.confirm()
        #expect(order.flow.phase == .ended(.otherDrive))
        await link.settle()
        #expect(link.count(goFrame) == 1, "Nur die Fahrt von Hand")
    }

    // MARK: Ablehnung und fehlende Bestätigung

    @Test
    func aRejectedOrUnconfirmedDriveEndsTheOrder() async throws {
        let setup = try await Setup()
        let (order, link) = (setup.order, setup.link)
        defer { setup.close() }
        order.submit("Fahr in den Testraum")
        #expect(await eventually { order.flow.currentRoomID == "room-test" })
        try await setup.tick(2)
        order.confirm()
        // Wortlaut des mission_manager, ohne Punkt am Ende.
        let refusal = "NOT-AUS aktiv oder unbekannt - keine Raumfahrt"
        await link.deliver(try flowMissionFrame("idle", rejection: refusal), on: setup.socket)
        #expect(await eventually { order.flow.phase == .ended(.driveRefused("Abgelehnt: \(refusal)")) })
        #expect(setup.card.ending?.detail == "Abgelehnt: \(refusal). Der Auftrag ist beendet.")

        order.submit("Fahr in den Testraum")
        #expect(await eventually { order.flow.currentRoomID == "room-test" })
        try await setup.tick(2, rejection: refusal)
        order.confirm()
        guard case .driveRequested = order.flow.phase else {
            Issue.record("Bestätigung sollte ausstehen, war \(order.flow.phase)")
            return
        }
        // 2,5 s ohne Antwort von Amadeus.
        try await setup.tick(2.6, rejection: refusal)
        #expect(await eventually { order.flow.phase == .ended(.driveUnconfirmed) })
        await link.settle()
        #expect(setup.service.log.count == 4)
    }

    /// Der Kartenmanager meldet sich kurz ungültig, während die KI überlegt:
    /// Die Räume sind dann unbekannt. Das ist weder ein Fehler der KI noch
    /// eine Wohnung ohne Räume.
    @Test
    func unknownRoomsLockTheProposalAndBlameNobody() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        defer { setup.close() }
        let framesBefore = link.sentFrames.count
        order.submit("Fahr in den Testraum")
        await link.deliver(try flowJSON([
            "op": "publish", "topic": "/robot_map_manager/status_json", "msg": ["data": "{}"]
        ]), on: setup.socket)
        #expect(!map.roomsAreKnown)
        #expect(await eventually { order.flow.currentRoomID == "room-test" })
        #expect(TextOrderPolicy.startBlockingReason(map.textOrderSituation) == MapActionBarPolicy.hintRoomsUnknown)
        try await setup.tick(2)
        order.confirm()
        #expect(setup.proposalProblem == "Nicht gesendet: Raum nicht in der aktuellen Karte.")
        await link.settle()
        #expect(link.sentFrames.count == framesBefore)
        // Sind sie wieder da, geht es nach einem neuen Tippen weiter.
        await link.deliver(try FlowMap().managerFrame, on: setup.socket)
        #expect(map.roomsAreKnown)
        try await setup.tick(1)
        order.confirm()
        #expect(map.roomDriveRequestState == .pending(.drive(roomName: "Testraum")))
    }

    @Test
    func leavingTheTabEndsTheOrder() async throws {
        let setup = try await Setup()
        let (map, order, link) = (setup.map, setup.order, setup.link)
        try await setup.startDriving()
        let teardown = try MapRosbridgeProtocol.connectionTeardownFrames()
        let framesBefore = link.sentFrames.count
        // Reihenfolge wie im Reiter: erst der Auftrag, dann die Verbindung.
        order.stop(.tab)
        map.stop()
        #expect(order.flow.phase == .ended(.leftTab(whileDriving: true)))
        #expect(await eventually { link.sentFrames.count == framesBefore + teardown.count })
        await link.finish()
        #expect(link.sentFrames.count == framesBefore + teardown.count, "Nur die Abmeldungen, kein Abbruch")
    }
}

// MARK: - Aufbau

enum FailedCancel: CaseIterable, Sendable {
    case sending, unconfirmed, refusedByNav2
}

/// Verbundener Karten-Controller in Raumfahrt, dazu der Auftrag mit
/// gespieltem Dienst. Beide laufen mit derselben stellbaren Uhr.
@MainActor
private final class Setup {
    static let command: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-test"]

    let link = FakeMapLink()
    let service = FakeOrderService()
    let map: RobotMapController
    let order: TextOrderController
    let socket: URLSessionWebSocketTask

    init() async throws {
        map = RobotMapController(seam: link.makeSeam())
        socket = try await link.connect(map)
        // Der Punkt liegt in keinem Raum (und an keinem Fahrziel).
        try await link.deliverRoomDriveReady(on: socket, pose: (1.5, 1.9, 0))
        service.now = link.now
        service.decide = { _ in ["art": "fahre", "raum_id": "room-test", "text": "genannt"] }
        order = service.controller(map)
        #expect(TextOrderPolicy.startBlockingReason(map.textOrderSituation) == nil)
    }

    /// Was die Karte „Auftrag in Worten“ gerade zeigt.
    var card: TextOrderCardContent {
        var reason: String?
        if case let .proposal(proposal) = order.flow.phase {
            reason = map.textOrderBlockingReason(roomID: proposal.roomID)
        }
        return TextOrderCardContent(
            flow: order.flow, situation: map.textOrderSituation, roomBlockingReason: reason
        )
    }

    var proposalProblem: String? {
        if case let .proposal(proposal) = order.flow.phase { return proposal.problem }
        return nil
    }

    /// Lässt Zeit vergehen; die Signale von Amadeus bleiben dabei frisch.
    func tick(_ seconds: TimeInterval, rejection: String = "") async throws {
        link.now += seconds
        service.now = link.now
        await link.deliver(try flowBoolFrame("/safety/estop", map.estopActive == true), on: socket)
        await link.deliver(try flowBoolFrame("/localization/ready", true), on: socket)
        await link.deliver(try flowPoseFrame(x: 1.5, y: 1.9, yaw: 0), on: socket)
        await link.deliver(
            try flowMissionFrame(
                map.missionStatus?.state ?? "idle",
                active: map.missionStatus?.activeCommand?.type == nil ? [:] : Self.command,
                rejection: rejection
            ),
            on: socket
        )
    }

    /// Missionsstatus der Fahrt in den Testraum.
    func mission(_ state: String, message: String? = nil) async throws {
        await link.deliver(try flowMissionFrame(state, active: Self.command, message: message), on: socket)
    }

    /// Auftrag, Vorschlag, „Fahren“, angenommen: Amadeus fährt.
    func startDriving() async throws {
        order.submit("Fahr in den Testraum")
        #expect(await eventually { self.order.flow.currentRoomID == "room-test" })
        try await tick(2)
        order.confirm()
        await link.settle()
        try await mission("running")
        #expect(await eventually {
            if case .driving = self.order.flow.phase { return true }
            return false
        })
    }

    func close() {
        order.stop(.tab)
        map.stop()
    }
}

/// Wartet (höchstens `timeout` Sekunden Echtzeit), bis `condition` gilt.
/// Reichlich bemessen: Die geliehenen Macs bei GitHub stocken manchmal.
@MainActor
private func eventually(_ timeout: TimeInterval = 20, _ condition: () -> Bool) async -> Bool {
    let deadline = Date().addingTimeInterval(timeout)
    while !condition() {
        if Date() >= deadline { return false }
        try? await Task.sleep(nanoseconds: 2_000_000)
    }
    return true
}
