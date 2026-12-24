import Combine
import Foundation

/// Verbindet den Auftrag in Worten mit dem Reiter „Karte“. Gelesen werden nur
/// vorhandene Werte; gefahren und abgebrochen wird nur über die vorhandenen
/// Wege `driveToRoom(id:)` und `cancelRoomDrive()` mit allen ihren Prüfungen.
extension RobotMapController: TextOrderRobot {
    var textOrderSituation: TextOrderSituation {
        TextOrderSituation(
            connectionUp: connectionIsUp,
            estopActive: estopIsFresh && estopActive == true,
            mission: .init(status: missionStatus, isFresh: missionStatusIsFresh),
            driveRequest: textOrderDriveRequest,
            canCancelDrive: canCancelRoomDrive,
            lastOutcome: roomDriveOutcome,
            roomsAreKnown: roomsAreKnown,
            rooms: TextOrderSituation.rooms(from: displayedRooms),
            location: TextOrderSituation.location(marker: robotPoseMarker, rooms: displayedRooms),
            blockingReason: roomDriveBlockingReason
        )
    }

    private var textOrderDriveRequest: TextOrderSituation.DriveRequest {
        switch roomDriveRequestState {
        case .idle, .succeeded, .failed:
            return .none
        case .pending(.drive):
            return .pending
        case .pending(.cancel):
            return .canceling
        case let .rejected(message):
            return .refused(message)
        case .unconfirmed:
            return .unconfirmed
        }
    }

    func textOrderBlockingReason(roomID: String) -> String? {
        guard let room = displayedRooms.first(where: { $0.id == roomID }) else {
            return "Raum nicht in der aktuellen Karte."
        }
        return roomDriveBlockingReason(for: room)
    }

    func sendTextOrderDrive(roomID: String) -> String? {
        // Bei einer offenen Anfrage sendet `driveToRoom` nichts und lässt die
        // alte Anzeige stehen. Das darf hier nicht als „gesendet“ gelten.
        if case .pending = roomDriveRequestState {
            return "Nicht gesendet: Eine andere Anfrage ist noch offen."
        }
        driveToRoom(id: roomID)
        switch roomDriveRequestState {
        case .pending(.drive):
            return nil
        case let .failed(message):
            return message
        case .idle, .succeeded, .rejected, .unconfirmed, .pending(.cancel):
            return "Nicht gesendet."
        }
    }

    func cancelTextOrderDrive() {
        guard canCancelRoomDrive else { return }
        cancelRoomDrive()
    }

    func onTextOrderChange(_ handler: @escaping @MainActor () -> Void) -> AnyCancellable {
        // `objectWillChange` meldet vor der Änderung. Der nächste Durchlauf
        // der Hauptschlange sieht den vollständigen neuen Stand.
        objectWillChange
            .receive(on: DispatchQueue.main)
            .sink { _ in
                MainActor.assumeIsolated {
                    handler()
                }
            }
    }
}
