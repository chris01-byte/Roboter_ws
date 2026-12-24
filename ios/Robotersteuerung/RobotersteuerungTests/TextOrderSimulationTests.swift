import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import Testing
@testable import Robotersteuerung

// Zufällige Bedienung gegen einen gespielten Roboter, mit dem echten
// Karten-Controller: Aufträge in Worten, „Hinfahren“ und Abbruch von Hand,
// NOT-AUS, Funkstau, verlorene Zwischenstände, Fahrten, die sofort scheitern.
// Gezählt wird, was wirklich an Amadeus ging: nie ein Raumauftrag oder
// Abbruch ohne das Tippen dazu, und kein Auftrag bleibt hängen.
//
// Der Zufall ist bei jedem Lauf gleich. Läuft nur im iOS-Test-Target.

@Suite(.serialized)
@MainActor
struct TextOrderSimulationTests {
    @Test(arguments: [7, 8, 11])
    func nothingReachesTheRobotWithoutItsTap(seed: Int) async throws {
        var random = SeededGenerator(seed: UInt64(seed))
        let link = FakeMapLink()
        let service = FakeOrderService()
        let map = RobotMapController(seam: link.makeSeam())
        let socket = try await link.connect(map)
        try await link.deliverRoomDriveReady(on: socket, pose: (1.5, 1.9, 0))
        service.now = link.now
        let order = service.controller(map)
        defer {
            order.stop(.tab)
            map.stop()
        }
        service.decide = { _ in
            switch Int.random(in: 0..<10, using: &random) {
            case 0: ["art": "frage", "text": "Welcher Raum?"]
            case 1: ["art": "fertig", "text": "ok"]
            default: ["art": "fahre", "raum_id": "room-test", "text": "genannt"]
            }
        }

        let start = link.now
        var robot = SimulatedRobot()
        var time = 0.0
        /// Bis dahin kommt nichts durch, in keine Richtung.
        var jammedUntil = 0.0
        var underway: [(arrives: Double, command: [String: Any])] = []
        var read = link.sentFrames.count
        var driveTaps = 0, cancelTaps = 0
        var driveCommands = 0, cancelCommands = 0
        var waitingForConfirmationSince: Double?
        var orders = 0

        for _ in 0..<450 {
            time += 0.1
            link.now = start.addingTimeInterval(time)
            service.now = link.now
            if time > jammedUntil, Int.random(in: 0..<150, using: &random) == 0 {
                jammedUntil = time + Double.random(in: 0.5...5, using: &random)
            }

            // Der Mensch
            switch Int.random(in: 0..<28, using: &random) {
            case 0...5 where !order.flow.isActive:
                order.submit("Fahr in den Testraum")
                if order.flow.isActive { orders += 1 }
            case 6...14:
                order.confirm()
                if case .driveRequested = order.flow.phase, waitingForConfirmationSince == nil { driveTaps += 1 }
            case 15:
                order.answer("Testraum")
            case 16 where Int.random(in: 0..<3, using: &random) == 0:
                order.decline()
            case 17 where Int.random(in: 0..<3, using: &random) == 0:
                if case .driving = order.flow.phase, map.canCancelRoomDrive { cancelTaps += 1 }
                order.endOrder()
            case 18 where map.canCancelRoomDrive:
                map.cancelRoomDrive()
                cancelTaps += 1
            case 19 where Int.random(in: 0..<4, using: &random) == 0:
                if let room = map.displayedRooms.first(where: { $0.id == "room-test" }), map.canDrive(to: room) {
                    map.driveToRoom(id: room.id)
                    driveTaps += 1
                }
            case 20 where robot.estopActive || Int.random(in: 0..<8, using: &random) == 0:
                robot.setEstop(!robot.estopActive)
            default:
                break
            }
            await breathe()

            // Der Weg zum Roboter
            while read < link.sentFrames.count {
                if let command = missionCommand(in: link.sentFrames[read]) {
                    if command["type"] as? String == "cancel" { cancelCommands += 1 } else { driveCommands += 1 }
                    underway.append((
                        max(time, jammedUntil) + Double.random(in: 0.01...0.15, using: &random), command
                    ))
                }
                read += 1
            }
            #expect(driveCommands <= driveTaps, "Raumauftrag ohne Tippen bei \(time) s")
            #expect(cancelCommands <= cancelTaps, "Abbruch ohne Tippen bei \(time) s")
            while let next = underway.first, next.arrives <= time {
                underway.removeFirst()
                robot.receive(
                    next.command, at: time, duration: Double.random(in: 0.05...6, using: &random),
                    end: ["success", "success", "failed", "sofort"].randomElement(using: &random)!
                )
            }
            robot.advance(to: time)

            // Der Weg zurück: Im Funkstau geht jeder Zwischenstand verloren.
            if time >= jammedUntil {
                await link.deliver(try flowBoolFrame("/safety/estop", robot.estopActive), on: socket)
                await link.deliver(try flowBoolFrame("/localization/ready", true), on: socket)
                await link.deliver(try flowPoseFrame(x: 1.5, y: 1.9, yaw: 0), on: socket)
                await link.deliver(try robot.statusFrame(), on: socket)
            }
            map.refreshLiveSignals()
            await breathe()

            // Nichts bleibt hängen.
            if case .driveRequested = order.flow.phase {
                let since = waitingForConfirmationSince ?? time
                waitingForConfirmationSince = since
                #expect(time - since < 3, "Bestätigung steht seit \(time - since) s aus")
            } else {
                waitingForConfirmationSince = nil
            }
            if robot.estopActive, time > jammedUntil + 0.5 {
                #expect(!order.flow.isActive, "Auftrag läuft trotz NOT-AUS bei \(time) s")
            }
            if case .driving = order.flow.phase, time > jammedUntil + 0.5 {
                #expect(robot.isDriving, "Die Karte glaubt bei \(time) s an eine Fahrt, die es nicht gibt")
            }
        }
        // Es ist genug passiert, sonst prüfte dieser Test wenig.
        #expect(orders >= 5 && driveCommands >= 5, "\(orders) Aufträge, \(driveCommands) Fahrten")
        #expect(driveCommands == driveTaps, "Jedes angenommene Tippen kam genau einmal an")
        await link.finish()
    }

    /// Lässt offene Aufgaben (Senden, Beobachten, Antworten) laufen.
    private func breathe() async {
        await Task.yield()
        try? await Task.sleep(nanoseconds: 400_000)
    }

    private func missionCommand(in frame: String) -> [String: Any]? {
        guard let outer = try? JSONSerialization.jsonObject(with: Data(frame.utf8)) as? [String: Any],
              outer["topic"] as? String == "/mission_manager/command_json",
              let text = (outer["msg"] as? [String: Any])?["data"] as? String else {
            return nil
        }
        return try? JSONSerialization.jsonObject(with: Data(text.utf8)) as? [String: Any]
    }
}

/// Nimmt Raumaufträge an, lehnt ab, bricht ab und beendet Fahrten nach den
/// Regeln des mission_manager. Keine Aussage über das Fahren selbst.
private struct SimulatedRobot {
    private(set) var estopActive = false
    private var state = "idle"
    private var active: [String: Any] = [:]
    private var rejection = ""
    private var message = "Bereit"
    private var drive: (ends: Double, state: String)?
    private var cancelEffectiveAt: Double?

    var isDriving: Bool { drive != nil }

    mutating func receive(_ command: [String: Any], at time: Double, duration: Double, end: String) {
        if command["type"] as? String == "cancel" {
            guard drive != nil else {
                rejection = "Keine laufende Mission"
                return
            }
            guard cancelEffectiveAt == nil else {
                rejection = "Abbruch wurde bereits angefordert"
                return
            }
            cancelEffectiveAt = time + 0.4
            message = "Mission durch GUI abgebrochen; warte auf Action-Bestaetigung ..."
            return
        }
        guard drive == nil else {
            rejection = "Es laeuft bereits eine Mission"
            return
        }
        guard !estopActive else {
            rejection = "NOT-AUS aktiv oder unbekannt - keine Raumfahrt"
            return
        }
        rejection = ""
        active = command
        if end == "sofort" {
            // Nav2 nicht erreichbar: nie „running“.
            finish("failed", "Nav2 nicht erreichbar.")
        } else {
            state = "running"
            message = "Fahrt wird gestartet."
            drive = (time + duration, end)
        }
    }

    mutating func advance(to time: Double) {
        guard let drive else { return }
        if let cancelEffectiveAt, cancelEffectiveAt <= min(time, drive.ends) {
            finish("canceled", "Raumfahrt abgebrochen.")
        } else if drive.ends <= time {
            finish(drive.state, drive.state == "success" ? "Raumziel erreicht." : "Weg versperrt")
        }
    }

    mutating func setEstop(_ active: Bool) {
        estopActive = active
        if active, drive != nil {
            finish("canceled", "NOT-AUS: Raumfahrt beendet.")
        }
    }

    private mutating func finish(_ state: String, _ message: String) {
        self.state = state
        self.message = message
        drive = nil
        cancelEffectiveAt = nil
    }

    func statusFrame() throws -> String {
        try flowMissionFrame(
            state, active: active, rejection: rejection,
            cancelPending: cancelEffectiveAt != nil, message: message
        )
    }
}
