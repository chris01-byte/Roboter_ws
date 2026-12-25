import SwiftUI
import UIKit

struct RobotMapView: View {
    private enum RoomEditorPhase: Equatable {
        case inactive
        case polygon
        case details
        case navigationGoal
        /// Fahrziel eines gespeicherten Raums auf der Karte wählen.
        case roomGoal
    }

    /// Fahrziel aus der Position von Amadeus ohne Standortbestätigung; es
    /// wird erst nach der Warnung gesendet.
    private struct UnverifiedPoseGoal {
        let roomID: String
        let roomName: String
        let goal: SemanticNavigationGoal
    }

    @EnvironmentObject private var robotController: RobotController
    @Environment(\.scenePhase) private var scenePhase

    @StateObject private var mapController = RobotMapController()
    /// Auftrag in Worten: Die KI schlägt vor, gefahren wird über `mapController`.
    @StateObject private var textOrder = TextOrderController()
    /// Angefangener Text. Nur die Karte „Auftrag in Worten“ beobachtet ihn;
    /// sonst zeichnete sich bei jedem Buchstaben der ganze Reiter neu.
    @State private var textOrderDraft = TextOrderDraft()
    /// In einem Textfeld von „Auftrag in Worten“ wird getippt.
    @State private var isTypingTextOrder = false
    @State private var showsTextOrderSettings = false
    @State private var isVisible = false
    /// Für welche Verbindung die Rückfrage „NOT-AUS freigeben?“ offen ist.
    @State private var estopReleaseTarget: MapEmergencyStopPresentation?
    /// Eine bestätigte Freigabe wurde nicht gesendet (Zustand inzwischen anders).
    @State private var estopReleaseNotice: String?
    @State private var roomEditorPhase: RoomEditorPhase = .inactive
    @State private var roomName = ""
    @State private var roomPoints: [MapPoint] = []
    @State private var navigationGoal: MapPoint?
    @State private var navigationYaw = 0.0
    @State private var roomEditorError: String?
    @State private var selectedRoomID: String?
    @State private var roomPendingDeletion: SemanticRoom?
    /// Raum, dessen Fahrziel gerade auf der Karte gewählt wird.
    @State private var goalEditRoomID: String?
    /// Raum, für den die Wahl „Hier, wo Amadeus steht“ / „Auf der Karte
    /// wählen“ offen ist.
    @State private var goalChoiceRoomID: String?
    @State private var roomGoalPendingRemoval: SemanticRoom?
    @State private var unverifiedPoseGoal: UnverifiedPoseGoal?
    /// Rückmeldung der Kartenleiste zum letzten eigenen Speichern (Fahrziel
    /// setzen oder entfernen, neuer Raum).
    @State private var writeFeedback: MapWriteFeedback?
    /// Letzte Handlung an Karte, Kartenleiste oder Raumliste. Ältere
    /// Meldungen der Kartenleiste gelten damit als gesehen.
    @State private var noticesDismissedAt: Date?
    /// Raum, für den in der Kartenleiste die Wahl „Hier, wo Amadeus steht“ /
    /// „Auf der Karte wählen“ offen ist.
    @State private var barGoalChoiceRoomID: String?
    /// Raum, für den die Kartenleiste „Zu … fahren?“ fragt.
    @State private var barRoomToDrive: SemanticRoom?
    /// Meldung der Kartenleiste zum Raumeditor (z. B. Entwurf verworfen, weil
    /// sich die Kartenbasis geändert hat), 10 s.
    @State private var editorNotice: MapActionBarNotice?
    /// Jede Erhöhung scrollt die Karte samt Kartenleiste ins Bild.
    @State private var mapScrollRequest = 0
    /// Jede Erhöhung scrollt den Bereich „Räume“ (Name des neuen Raums) ins Bild.
    @State private var roomsScrollRequest = 0
    /// Jede Erhöhung scrollt die Karte „Auftrag in Worten“ ins Bild.
    @State private var textOrderScrollRequest = 0
    /// Fester Beginn des 1-s-Takts der Kartenleiste (bleibt beim Neuzeichnen).
    @State private var barClockStart = Date()

    /// Kennung der Karte (mit Kartenleiste) für `ScrollViewReader`.
    private static let mapCardScrollID = "karte-mit-kartenleiste"
    /// Kennung des Bereichs „Räume“ für `ScrollViewReader`.
    private static let roomsCardScrollID = "bereich-raeume"
    /// Kennung der Karte „Auftrag in Worten“ für `ScrollViewReader`.
    private static let textOrderScrollID = "auftrag-in-worten"

    var body: some View {
        ZStack {
            RobotPalette.background
                .ignoresSafeArea()

            ScrollViewReader { proxy in
                ScrollView {
                    // VStack statt LazyVStack: Die Karte muss für scrollTo
                    // immer angelegt sein, auch wenn sie noch unter dem Rand liegt.
                    VStack(spacing: 12) {
                        header
                        connectionNotice
                        // Im Raumfahrt-Betrieb ohne Kartierdienst wäre „Kartierdienst
                        // nicht erreichbar“ irreführend.
                        if !mapController.roomDriveModeDetected || mapController.mappingServiceDetected {
                            HandMappingCard(mapController: mapController)
                        }
                        semanticControls
                            .id(Self.roomsCardScrollID)
                        if mapController.roomDriveModeDetected {
                            RoomDriveCard(mapController: mapController)
                        }
                        mapCard
                            .id(Self.mapCardScrollID)
                        if showsTextOrderCard {
                            TextOrderCard(
                                order: textOrder,
                                mapController: mapController,
                                draft: textOrderDraft,
                                isTyping: $isTypingTextOrder,
                                openSettings: { showsTextOrderSettings = true },
                                needsAttention: bringTextOrderIntoView
                            )
                            .id(Self.textOrderScrollID)
                        }
                        mapInformation
                        TextOrderServiceRow(order: textOrder) {
                            showsTextOrderSettings = true
                        }
                        emergencySection
                        safetyFootnote
                    }
                    .padding(.horizontal, 14)
                    .padding(.top, 12)
                    .padding(.bottom, 24)
                    .frame(maxWidth: 760)
                    .frame(maxWidth: .infinity)
                }
                .scrollDismissesKeyboard(.interactively)
                .safeAreaInset(edge: .bottom, spacing: 0) {
                    // Wurde ein Sicherheitsknoten gesehen, steht der NOT-AUS fest
                    // am unteren Rand, gleich über welche Verbindung er sendet;
                    // kann keine senden, steht dort der gesperrte NOT-AUS.
                    if emergencyPresentation != .unavailableNotice {
                        emergencyStopBar
                            .background(keyboardWatcher)
                    }
                }
                .onChange(of: mapScrollRequest) { _ in
                    // Unterkante der Karte samt Leiste an die Unterkante des
                    // sichtbaren Bereichs: Leiste ganz, Karte so weit es passt.
                    // Erst nach dem Umbau der Ansicht scrollen.
                    DispatchQueue.main.async {
                        withAnimation(.easeInOut(duration: 0.3)) {
                            proxy.scrollTo(Self.mapCardScrollID, anchor: .bottom)
                        }
                    }
                }
                .onChange(of: roomsScrollRequest) { _ in
                    // Oberkante des Bereichs „Räume“ nach oben: Dort steht der
                    // Name des neuen Raums (Schritt 2).
                    DispatchQueue.main.async {
                        withAnimation(.easeInOut(duration: 0.3)) {
                            proxy.scrollTo(Self.roomsCardScrollID, anchor: .top)
                        }
                    }
                }
                .onChange(of: textOrderScrollRequest) { _ in
                    // Ein Vorschlag oder eine Rückfrage wartet, oder es wird
                    // getippt: Unterkante der Karte „Auftrag in Worten“ über
                    // den NOT-AUS. „Fahren“ ist in der ersten Sekunde gesperrt;
                    // das Scrollen kann es niemandem unter den Finger schieben.
                    DispatchQueue.main.async {
                        withAnimation(.easeInOut(duration: 0.3)) {
                            proxy.scrollTo(Self.textOrderScrollID, anchor: .bottom)
                        }
                    }
                }
            }
        }
        .modifier(TextOrderTabSupport(order: textOrder, showsSettings: $showsTextOrderSettings))
        .preferredColorScheme(.dark)
        .onAppear {
            isVisible = true
            mapController.restoreOfflineSnapshot()
            mapController.start(bridgeURL: robotController.bridgeURL)
            textOrder.start(robot: mapController)
        }
        .onDisappear {
            isVisible = false
            // Zuerst endet ein Auftrag in Worten, dann die Kartenverbindung.
            textOrder.stop(.tab)
            mapController.stop()
        }
        .onChange(of: robotController.bridgeURL) { newValue in
            guard isVisible else { return }
            mapController.start(bridgeURL: newValue)
        }
        .onChange(of: scenePhase) { phase in
            guard isVisible else { return }
            switch phase {
            case .active:
                mapController.start(bridgeURL: robotController.bridgeURL)
                textOrder.start(robot: mapController)
            case .background:
                textOrder.stop(.background)
                mapController.stop()
            case .inactive:
                break
            @unknown default:
                break
            }
        }
        .onChange(of: mapController.map?.contentFingerprint) { _ in
            guard roomEditorPhase != .inactive else { return }
            cancelRoomEditing(
                message: "Die Kartenbasis hat sich geändert. Der Raumentwurf wurde verworfen."
            )
        }
        .onChange(of: mapController.semanticWriteState) { state in
            if case .succeeded = state {
                resetRoomEditor()
            }
            updateWriteFeedback(observing: state.mapWriteObservation)
        }
        .onChange(of: selectedRoomID) { _ in
            // Die Wahl in der Kartenleiste gilt nur für den Raum, für den sie
            // geöffnet wurde.
            barGoalChoiceRoomID = nil
        }
        .onChange(of: emergencyPresentation) { presentation in
            // Eine offene Rückfrage gilt nur für die Verbindung, für die sie
            // geöffnet wurde; wechselt die Verbindung, schließt sie.
            if let target = estopReleaseTarget, target != presentation {
                estopReleaseTarget = nil
            }
            estopReleaseNotice = nil
        }
        .alert(
            "NOT-AUS freigeben?",
            isPresented: Binding(
                get: { estopReleaseTarget != nil },
                set: { if !$0 { estopReleaseTarget = nil } }
            ),
            presenting: estopReleaseTarget
        ) { target in
            Button("Abbrechen", role: .cancel) {}
            Button("Freigeben", role: .destructive) {
                warningHaptic()
                releaseEstop(confirmedFor: target)
            }
        } message: { _ in
            Text(
                "Nur freigeben, wenn der Gefahrenbereich kontrolliert wurde. "
                + "Der Roboter erhält anschließend wieder die Software-Freigabe."
            )
        }
        .confirmationDialog(
            "Raum löschen?",
            isPresented: Binding(
                get: { roomPendingDeletion != nil },
                set: { if !$0 { roomPendingDeletion = nil } }
            ),
            titleVisibility: .visible
        ) {
            if let room = roomPendingDeletion {
                Button("„\(room.name)“ löschen", role: .destructive) {
                    mapController.deleteRoom(id: room.id)
                    roomPendingDeletion = nil
                }
            }
            Button("Abbrechen", role: .cancel) {
                roomPendingDeletion = nil
            }
        } message: {
            Text("Nur die Beschriftung wird gelöscht. Die metrische Wohnungskarte bleibt unverändert.")
        }
    }

    private var header: some View {
        HStack(alignment: .center, spacing: 12) {
            VStack(alignment: .leading, spacing: 4) {
                Label("Wohnungskarte", systemImage: "map.fill")
                    .font(.title2.weight(.bold))
                    .foregroundStyle(RobotPalette.text)

                Text(mapSubtitle)
                    .font(.subheadline)
                    .foregroundStyle(RobotPalette.muted)
                    .lineLimit(2)
            }
            .frame(maxWidth: .infinity, alignment: .leading)

            StatusPill(
                text: mapController.streamState.label,
                tone: mapStatusTone
            )
        }
    }

    @ViewBuilder
    private var connectionNotice: some View {
        if let message = mapController.lastProtocolError {
            RobotCard {
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: "exclamationmark.triangle.fill")
                        .foregroundStyle(RobotPalette.highlight)
                    Text(message)
                        .font(.caption)
                        .foregroundStyle(RobotPalette.muted)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Button("Erneut") {
                        mapController.retry()
                    }
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(RobotPalette.accent)
                }
            }
        } else if mapController.streamState == .waitingForMap {
            RobotCard {
                HStack(spacing: 10) {
                    ProgressView()
                        .tint(RobotPalette.accent)
                    Text("Verbunden. Amadeus wartet auf eine Karte vom Topic /map.")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.muted)
                }
            }
        }
    }

    private var semanticControls: some View {
        RobotCard {
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 8) {
                    Label("Räume", systemImage: "square.3.layers.3d")
                        .font(.subheadline.weight(.semibold))
                    Spacer()
                    if let revision = mapController.semanticRevision {
                        Text("Revision \(revision)")
                            .font(.caption2.monospacedDigit())
                            .foregroundStyle(RobotPalette.muted)
                    }
                }

                if roomEditorPhase == .inactive {
                    roomOverviewControls
                } else {
                    roomEditorControls
                }

                semanticOperationNotice
                if roomEditorPhase == .inactive, let error = roomEditorError {
                    Label(error, systemImage: "exclamationmark.triangle.fill")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.highlight)
                }
            }
        }
        .alert(
            "Standort nicht bestätigt",
            isPresented: Binding(
                get: { unverifiedPoseGoal != nil },
                set: { if !$0 { unverifiedPoseGoal = nil } }
            ),
            presenting: unverifiedPoseGoal
        ) { pending in
            Button("Abbrechen", role: .cancel) {}
            Button("Trotzdem setzen") {
                applyNavigationGoal(pending.goal, toRoomID: pending.roomID, roomName: pending.roomName)
            }
        } message: { pending in
            Text(
                "Amadeus meldet keine Standortbestätigung. Nur setzen, wenn der Punkt "
                    + "auf der Karte dort liegt, wo Amadeus in „\(pending.roomName)“ wirklich steht."
            )
        }
    }

    @ViewBuilder
    private var roomOverviewControls: some View {
        if mapController.canEditRooms {
            HStack(spacing: 10) {
                Button {
                    beginRoomEditing()
                } label: {
                    Label("Raum hinzufügen", systemImage: "plus")
                }
                .buttonStyle(.borderedProminent)
                .tint(RobotPalette.accent)
                // Während einer Raumfahrt gesperrt (Grund unter der Liste).
                .disabled(roomEditBlockedReason != nil)

                Text("\(mapController.displayedRooms.count) gespeichert")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
            }
        } else if mapController.canSaveCurrentMapForRooms || mapController.mapSaveState.isPending {
            Button {
                mapController.saveCurrentMapForRooms()
            } label: {
                HStack(spacing: 8) {
                    if mapController.mapSaveState.isPending {
                        ProgressView().tint(.white)
                    } else {
                        Image(systemName: "externaldrive.badge.plus")
                    }
                    Text(
                        mapController.mapSaveState.isPending
                            ? "Karte wird gespeichert …"
                            : "Karte für Räume speichern"
                    )
                }
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .tint(RobotPalette.accent)
            .disabled(mapController.mapSaveState.isPending)
        } else if mapController.manualMapSaveBlockedByMappingService {
            Text("Während der Kartierung speichert „Fertig – Karte speichern“ die Karte.")
                .font(.caption)
                .foregroundStyle(RobotPalette.muted)
        }

        roomList

        if let issue = mapController.roomEditDriveLockReason ?? mapController.semanticBindingIssue {
            Label(issue, systemImage: "lock.trianglebadge.exclamationmark")
                .font(.caption)
                .foregroundStyle(RobotPalette.highlight)
        } else {
            Label(
                mapController.roomDriveModeDetected
                    ? "Raumflächen sind Beschriftungen. \(drivingRule)"
                    : "Raumflächen sind Beschriftungen. Sie lösen keine Fahrt aus.",
                systemImage: "checkmark.shield"
            )
            .font(.caption)
            .foregroundStyle(RobotPalette.muted)
        }
    }

    /// Liste der gespeicherten Räume; der gewählte Raum zeigt seine Aktionen.
    @ViewBuilder
    private var roomList: some View {
        if !mapController.displayedRooms.isEmpty {
            VStack(spacing: 6) {
                ForEach(mapController.displayedRooms) { room in
                    roomRow(room)
                }
            }
            .confirmationDialog(
                "Fahrziel entfernen?",
                isPresented: Binding(
                    get: { roomGoalPendingRemoval != nil },
                    set: { if !$0 { roomGoalPendingRemoval = nil } }
                ),
                titleVisibility: .visible,
                presenting: roomGoalPendingRemoval
            ) { room in
                Button("Fahrziel von „\(room.name)“ entfernen", role: .destructive) {
                    applyNavigationGoal(nil, toRoomID: room.id, roomName: room.name)
                }
                Button("Abbrechen", role: .cancel) {}
            } message: { _ in
                Text("Die Fläche bleibt. Ohne Fahrziel ist keine Raumfahrt zu diesem Raum möglich.")
            }
        }
    }

    private func roomRow(_ room: SemanticRoom) -> some View {
        let isSelected = room.id == selectedRoomID
        return VStack(alignment: .leading, spacing: 10) {
            Button {
                noteMapInteraction()
                selectedRoomID = isSelected ? nil : room.id
                goalChoiceRoomID = nil
            } label: {
                HStack(spacing: 10) {
                    Circle()
                        .fill(roomColor(room.color))
                        .frame(width: 12, height: 12)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(room.name)
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(RobotPalette.text)
                        roomGoalCaption(room)
                    }
                    Spacer(minLength: 0)
                    Image(systemName: isSelected ? "chevron.up" : "chevron.down")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.muted)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Raum \(room.name)")

            if isSelected {
                roomActions(room)
            }
        }
        .padding(10)
        .background(RobotPalette.surfaceRaised)
        .overlay {
            RoundedRectangle(cornerRadius: 9, style: .continuous)
                .stroke(isSelected ? Color.white.opacity(0.55) : RobotPalette.line, lineWidth: 1)
        }
        .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
    }

    /// Zeile unter dem Raumnamen. Ein gespeichertes Fahrziel, das die Prüfung
    /// gegen die Live-Karte nicht mehr besteht, steht als Grund da.
    @ViewBuilder
    private func roomGoalCaption(_ room: SemanticRoom) -> some View {
        if room.navigationGoal == nil {
            Text("Kein Fahrziel")
                .font(.caption2)
                .foregroundStyle(RobotPalette.muted)
        } else if let issue = mapController.storedGoalIssue(for: room) {
            Label(issue, systemImage: "exclamationmark.triangle.fill")
                .font(.caption2)
                .foregroundStyle(RobotPalette.highlight)
                .multilineTextAlignment(.leading)
                .fixedSize(horizontal: false, vertical: true)
        } else {
            Text("Fahrziel hinterlegt")
                .font(.caption2)
                .foregroundStyle(RobotPalette.muted)
        }
    }

    @ViewBuilder
    private func roomActions(_ room: SemanticRoom) -> some View {
        if goalChoiceRoomID == room.id {
            VStack(alignment: .leading, spacing: 8) {
                Text("Fahrziel setzen")
                    .font(.caption.weight(.semibold))
                Button {
                    setNavigationGoalFromRobotPose(for: room)
                } label: {
                    Label("Hier, wo Amadeus steht", systemImage: "location.circle")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(RobotPalette.accent)
                .disabled(roomEditBlockedReason != nil)
                Text(robotPositionHint)
                    .font(.caption2)
                    .foregroundStyle(RobotPalette.muted)
                    .fixedSize(horizontal: false, vertical: true)
                Button {
                    beginGoalEditing(for: room)
                } label: {
                    Label("Auf der Karte wählen", systemImage: "hand.tap")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
                .disabled(roomEditBlockedReason != nil)
                Button("Abbrechen") {
                    goalChoiceRoomID = nil
                }
                .buttonStyle(.bordered)
            }
        } else {
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 9) {
                    Button {
                        noteMapInteraction()
                        goalChoiceRoomID = room.id
                        roomEditorError = nil
                    } label: {
                        Label("Fahrziel setzen", systemImage: "mappin.and.ellipse")
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(RobotPalette.accent)
                    .disabled(roomEditBlockedReason != nil)
                    Spacer(minLength: 0)
                    Button(role: .destructive) {
                        roomPendingDeletion = room
                    } label: {
                        Label("Löschen", systemImage: "trash")
                            .labelStyle(.iconOnly)
                    }
                    .disabled(roomEditBlockedReason != nil)
                    .accessibilityLabel("Raum \(room.name) löschen")
                }
                if room.navigationGoal != nil {
                    Button(role: .destructive) {
                        roomGoalPendingRemoval = room
                    } label: {
                        Label("Fahrziel entfernen", systemImage: "mappin.slash")
                    }
                    .buttonStyle(.bordered)
                    .disabled(roomEditBlockedReason != nil)
                }
            }
        }
    }

    /// Hinweis unter „Hier, wo Amadeus steht“ (nur Anzeige).
    private var robotPositionHint: String {
        switch mapController.robotPoseGoalPreview {
        case let .blocked(reason):
            return reason
        case let .available(_, _, _, confirmed):
            return confirmed
                ? "Standort bestätigt: Stelle und Blickrichtung von Amadeus werden übernommen."
                : "Standort nicht bestätigt: Übernahme nur nach einer Warnung."
        }
    }

    private var roomEditorControls: some View {
        VStack(alignment: .leading, spacing: 11) {
            if roomEditorPhase == .polygon {
                Text("Schritt 1 von 3: Fläche markieren")
                    .font(.subheadline.weight(.semibold))
                Text("Tippe mindestens drei Eckpunkte der Raumgrenze in Reihenfolge an. Zoomen und Verschieben bleiben möglich.")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
                // Dieselben Knöpfe stehen in der Kartenleiste unter der Karte.
                HStack(spacing: 9) {
                    Button("Abbrechen") { resetRoomEditor() }
                        .buttonStyle(.bordered)
                    Button {
                        undoLastRoomPoint()
                    } label: {
                        Label("Rückgängig", systemImage: "arrow.uturn.backward")
                    }
                    .buttonStyle(.bordered)
                    // Während einer Raumfahrt ist der Entwurf pausiert (Kartenleiste).
                    .disabled(roomPoints.isEmpty || mapController.roomEditDriveLockReason != nil)
                    Spacer()
                    Button("Weiter") {
                        continueToRoomDetails()
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(RobotPalette.accent)
                    .disabled(
                        !SemanticGeometry.isSimplePolygon(roomPoints)
                            || mapController.roomEditDriveLockReason != nil
                    )
                }
            } else if roomEditorPhase == .details {
                Text("Schritt 2 von 3: Raum speichern")
                    .font(.subheadline.weight(.semibold))
                Text("Ein Fahrziel ist optional. Speichere nur die Fläche oder ergänze einen Zielpunkt für spätere Navigation.")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
                TextField("Raumname, z. B. Wohnzimmer", text: $roomName)
                    .textInputAutocapitalization(.words)
                    .autocorrectionDisabled(false)
                    .padding(.horizontal, 11)
                    .frame(minHeight: 44)
                    .background(RobotPalette.surfaceRaised)
                    .overlay {
                        RoundedRectangle(cornerRadius: 9, style: .continuous)
                            .stroke(RobotPalette.line, lineWidth: 1)
                    }
                    .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                    .disabled(mapController.semanticWriteState.isPending)
                HStack(spacing: 9) {
                    Button("Abbrechen") { resetRoomEditor() }
                        .buttonStyle(.bordered)
                    Button("Grenze ändern") {
                        roomEditorPhase = .polygon
                        roomEditorError = nil
                    }
                    .buttonStyle(.bordered)
                    .disabled(mapController.roomEditDriveLockReason != nil)
                    Spacer()
                }
                Button("Nur Fläche speichern") { saveRoom() }
                    .buttonStyle(.borderedProminent)
                    .tint(RobotPalette.accent)
                    .frame(maxWidth: .infinity)
                    .disabled(!canSaveRoom)
                Button {
                    noteMapInteraction()
                    roomEditorPhase = .navigationGoal
                    roomEditorError = nil
                    requestMapScroll()
                } label: {
                    Label("Fahrziel hinzufügen", systemImage: "mappin.and.ellipse")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
                .disabled(!canSaveRoom)
            } else if roomEditorPhase == .roomGoal {
                // Anleitung, Prüfgrund, Blickrichtung und Speichern stehen
                // in der Kartenleiste direkt unter der Karte.
                Text("Fahrziel für „\(goalEditRoom?.name ?? "Raum")“")
                    .font(.subheadline.weight(.semibold))
                mapPointerRow
            } else {
                Text("Schritt 3 von 3: Fahrziel festlegen")
                    .font(.subheadline.weight(.semibold))
                mapPointerRow
            }
            // Fehler beim Wählen eines Fahrziels stehen in der Kartenleiste.
            if roomEditorPhase == .polygon || roomEditorPhase == .details,
               let error = roomEditorError {
                Label(error, systemImage: "exclamationmark.triangle.fill")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.danger)
            }
        }
    }

    /// Steht im Bereich „Räume“, solange ein Fahrziel auf der Karte gewählt
    /// wird; ein Tippen scrollt zur Karte.
    private var mapPointer: some View {
        Button {
            requestMapScroll()
        } label: {
            Label("Fahrziel wird auf der Karte gewählt – unten.", systemImage: "arrow.down.circle")
                .font(.caption)
                .foregroundStyle(RobotPalette.muted)
        }
        .buttonStyle(.plain)
    }

    /// Hinweis zur Karte und ein Ausweg, auch wenn die Kartenleiste gerade
    /// etwas anderes zeigt (z. B. eine laufende Fahrt, während der die Wahl
    /// pausiert): beim gespeicherten Raum „Abbrechen“, in Schritt 3 eines
    /// neuen Raums „Zurück“ zum Namen (Fläche und Name bleiben).
    @ViewBuilder
    private var mapPointerRow: some View {
        HStack(spacing: 9) {
            mapPointer
            Spacer(minLength: 0)
            if roomEditorPhase == .navigationGoal {
                Button("Zurück") {
                    noteMapInteraction()
                    navigationGoal = nil
                    roomEditorPhase = .details
                    roomEditorError = nil
                }
                .buttonStyle(.bordered)
            } else {
                Button("Abbrechen") {
                    noteMapInteraction()
                    resetRoomEditor()
                }
                .buttonStyle(.bordered)
            }
        }
    }

    /// Blickrichtung des Fahrziels; der Pfeil auf der Karte folgt ihr.
    private var yawSlider: some View {
        HStack {
            Text("Blickrichtung").font(.caption)
            Slider(value: $navigationYaw, in: -Double.pi...Double.pi)
                .tint(RobotPalette.accent)
            Text("\(Int(navigationYaw * 180 / .pi))°")
                .font(.caption.monospacedDigit())
                .frame(width: 42, alignment: .trailing)
        }
        .disabled(mapController.semanticWriteState.isPending)
    }

    /// Name da, Räume bearbeitbar (Kartenbindung gültig, keine Raumfahrt),
    /// keine Änderung offen.
    private var canSaveRoom: Bool {
        !roomName.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
            roomEditBlockedReason == nil && !mapController.semanticWriteState.isPending
    }

    @ViewBuilder
    private var semanticOperationNotice: some View {
        switch mapController.mapSaveState {
        case let .succeeded(message):
            Label(message, systemImage: "checkmark.circle.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.success)
        case let .failed(message):
            Label(message, systemImage: "xmark.octagon.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
        case let .statusUnknown(message):
            VStack(alignment: .leading, spacing: 7) {
                Label(message, systemImage: "arrow.trianglehead.2.clockwise.rotate.90")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.danger)
                Button("Kartenstand neu laden") {
                    mapController.retry()
                }
                .buttonStyle(.bordered)
            }
        case .idle, .pending:
            EmptyView()
        }

        switch mapController.semanticWriteState {
        case let .pending(message):
            Label(message, systemImage: "arrow.triangle.2.circlepath")
                .font(.caption)
                .foregroundStyle(RobotPalette.highlight)
        case let .succeeded(message):
            Label(message, systemImage: "checkmark.circle.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.success)
        case let .failed(message):
            Label(message, systemImage: "xmark.octagon.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
        case let .revisionConflict(message), let .statusUnknown(message):
            VStack(alignment: .leading, spacing: 7) {
                Label(message, systemImage: "arrow.trianglehead.2.clockwise.rotate.90")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.danger)
                Button("Kartenstand neu laden") {
                    mapController.retry()
                }
                .buttonStyle(.bordered)
            }
        case .idle:
            EmptyView()
        }
    }

    private var mapCard: some View {
        RobotCard {
            VStack(alignment: .leading, spacing: 12) {
                RobotMapCanvas(
                    image: mapController.mapImage,
                    map: mapController.map,
                    rooms: mapController.displayedRooms,
                    // Ohne eigene Wahl ist der Raum hervorgehoben, den die KI
                    // vorschlägt oder zu dem Amadeus dafür fährt.
                    selectedRoomID: selectedRoomID ?? textOrder.flow.currentRoomID,
                    draftPoints: roomPoints,
                    draftNavigationGoal: navigationGoal,
                    draftNavigationYaw: navigationYaw,
                    robotMarker: mapController.robotPoseMarker,
                    editorIsActive: roomEditorPhase != .inactive,
                    onMapTap: handleMapTap,
                    contentID: mapController.map.map {
                        $0.contentFingerprint
                    } ?? "keine-karte",
                    showsOfflineOverlay: mapController.map != nil && !mapController.streamState.isLive
                )
                .frame(minHeight: 330, idealHeight: 420, maxHeight: 470)

                Rectangle()
                    .fill(RobotPalette.line)
                    .frame(height: 1)
                mapActionBar
            }
        }
    }

    // MARK: Kartenleiste

    /// Kartenleiste direkt unter der Karte: der eine Ort für die Rückmeldung
    /// zur Karte (Fahrt, Speichern, Fahrziel wählen, angetippter Raum). Was
    /// sie zeigt, entscheidet `MapActionBarPolicy`; der Takt von 1 s lässt
    /// Meldungen nach 5 bzw. 10 s verschwinden. Gesendet wird nur über die
    /// bestehenden Wege des Controllers.
    private var mapActionBar: some View {
        TimelineView(.periodic(from: barClockStart, by: 1)) { _ in
            mapActionBarBody(MapActionBarPolicy.content(mapActionBarInput(now: Date())))
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .confirmationDialog(
            barDriveDialogTitle,
            isPresented: Binding(
                get: { barRoomToDrive != nil },
                set: { if !$0 { barRoomToDrive = nil } }
            ),
            titleVisibility: .visible,
            presenting: barRoomToDrive
        ) { room in
            Button("Fahren") {
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                noteMapInteraction()
                mapController.driveToRoom(id: room.id)
            }
            Button("Abbrechen", role: .cancel) {}
        } message: { _ in
            Text("Amadeus fährt allein zum Fahrziel. NOT-AUS bereithalten.")
        }
    }

    /// Titel der Rückfrage „Zu … fahren?“ als `String` (wie
    /// `RoomDriveCard.driveDialogTitle`).
    private var barDriveDialogTitle: String {
        guard let room = barRoomToDrive else { return "" }
        return "Zu „\(room.name)“ fahren?"
    }

    /// Momentaufnahme für `MapActionBarPolicy` aus Controller und Ansicht.
    private func mapActionBarInput(now: Date) -> MapActionBarInput {
        let room = selectedRoom
        return MapActionBarInput(
            now: now,
            roomDriveMode: mapController.roomDriveModeDetected,
            missionStatus: mapController.missionStatus,
            missionStatusIsFresh: mapController.missionStatusIsFresh,
            canCancelDrive: mapController.canCancelRoomDrive,
            cancelRequestPending: mapController.roomDriveSignals.cancelRequestPending,
            driveRequest: mapController.roomDriveRequestNotice,
            driveOutcome: mapController.roomDriveOutcome,
            interruptedDrive: mapController.interruptedRoomDrive,
            writeFeedback: writeFeedback,
            noticesDismissedAt: noticesDismissedAt,
            editorNotice: editorNotice,
            editor: mapEditorStep,
            editorError: roomEditorPhase == .inactive ? nil : roomEditorError,
            roomsKnown: mapController.roomsAreKnown,
            hasRooms: !mapController.displayedRooms.isEmpty,
            selectedRoom: room,
            selectedRoomGoalIssue: room.flatMap { mapController.storedGoalIssue(for: $0) },
            selectedRoomDriveBlockingReason: room.flatMap { mapController.roomDriveBlockingReason(for: $0) },
            goalChoicesOpen: room != nil && barGoalChoiceRoomID == room?.id,
            roomEditBlockedReason: roomEditBlockedReason
        )
    }

    private var selectedRoom: SemanticRoom? {
        guard let selectedRoomID else { return nil }
        return mapController.displayedRooms.first { $0.id == selectedRoomID }
    }

    /// Warum Räume und Fahrziele gerade nicht bearbeitbar sind (Raumfahrt
    /// läuft oder Kartenbindung ungültig); `nil`: bearbeitbar.
    private var roomEditBlockedReason: String? {
        mapController.roomEditBlockedReason
    }

    private var mapEditorStep: MapEditorStep {
        switch roomEditorPhase {
        case .inactive:
            return .none
        case .polygon:
            return .drawingRoom(pointCount: roomPoints.count)
        case .details:
            return .namingRoom
        case .navigationGoal:
            let name = roomName.trimmingCharacters(in: .whitespacesAndNewlines)
            return .choosingGoal(
                roomName: name.isEmpty ? "neuer Raum" : name,
                isNewRoom: true,
                pointChosen: navigationGoal != nil
            )
        case .roomGoal:
            return .choosingGoal(
                roomName: goalEditRoom?.name ?? "Raum",
                isNewRoom: false,
                pointChosen: navigationGoal != nil
            )
        }
    }

    @ViewBuilder
    private func mapActionBarBody(_ content: MapActionBarContent) -> some View {
        VStack(alignment: .leading, spacing: 9) {
            switch content {
            case let .driving(drive):
                barDriving(drive)
            case let .driveInterrupted(drive):
                barDriveInterrupted(drive)
            case let .driveRequest(notice):
                barDriveRequest(notice)
            case let .driveFinished(outcome):
                barDriveFinished(outcome)
            case let .writing(feedback):
                HStack(spacing: 8) {
                    ProgressView()
                        .tint(RobotPalette.accent)
                    Text(feedback.text)
                        .font(.subheadline)
                        .foregroundStyle(RobotPalette.text)
                        .fixedSize(horizontal: false, vertical: true)
                }
            case let .writeResult(feedback):
                barWriteResult(feedback)
            case let .notice(text):
                Label(text, systemImage: "exclamationmark.triangle.fill")
                    .font(.subheadline)
                    .foregroundStyle(RobotPalette.highlight)
                    .fixedSize(horizontal: false, vertical: true)
            case let .drawingRoom(drawing):
                barDrawing(drawing)
            case .namingRoom:
                barNaming
            case let .choosingGoal(choice):
                barGoalChoice(choice)
            case let .room(room):
                barRoom(room)
            case let .hint(text):
                Label(text, systemImage: "hand.tap")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .animation(.easeOut(duration: 0.15), value: content)
    }

    /// a. Raumfahrt läuft: Ziel und Meldung, Fortschritt, „Fahrt abbrechen“.
    @ViewBuilder
    private func barDriving(_ drive: MapActionBarDrive) -> some View {
        HStack(alignment: .top, spacing: 8) {
            if drive.isStale {
                Image(systemName: "clock.badge.exclamationmark")
                    .foregroundStyle(RobotPalette.highlight)
            } else if drive.progress == nil {
                ProgressView()
                    .tint(RobotPalette.accent)
                    .accessibilityLabel("Fahrt läuft")
            } else {
                Image(systemName: "location.fill")
                    .foregroundStyle(RobotPalette.accent)
            }
            Text(drive.title)
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.text)
                .fixedSize(horizontal: false, vertical: true)
        }
        if drive.isStale {
            Text(MapActionBarDrive.staleNote)
                .font(.caption)
                .foregroundStyle(RobotPalette.highlight)
                .fixedSize(horizontal: false, vertical: true)
        } else if let progress = drive.progress {
            ProgressView(value: progress)
                .tint(RobotPalette.accent)
                .accessibilityLabel("Fahrtfortschritt")
                .accessibilityValue("\(Int((progress * 100).rounded())) Prozent")
        }
        if let note = drive.cancelNote {
            HStack(spacing: 8) {
                ProgressView()
                    .tint(RobotPalette.highlight)
                Text(note)
                    .font(.caption)
                    .foregroundStyle(RobotPalette.highlight)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } else {
            Button(role: .destructive) {
                noteMapInteraction()
                UINotificationFeedbackGenerator().notificationOccurred(.warning)
                mapController.cancelRoomDrive()
            } label: {
                Label("Fahrt abbrechen", systemImage: "xmark.octagon.fill")
                    .frame(maxWidth: .infinity, minHeight: 36)
            }
            .buttonStyle(.borderedProminent)
            .tint(RobotPalette.danger)
            .disabled(!drive.canCancel)
        }
        if let problem = drive.requestProblem {
            Label(problem, systemImage: "xmark.octagon.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
        if let paused = drive.pausedEditor {
            barPausedEditor(paused)
        }
    }

    /// a. Verbindung während einer Raumfahrt (oder vor der Bestätigung von
    /// „Hinfahren“) unterbrochen: Ob Amadeus fährt, ist unbekannt, bis eine
    /// neue Verbindung einen Status liefert.
    @ViewBuilder
    private func barDriveInterrupted(_ drive: MapActionBarInterruptedDrive) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: "wifi.slash")
                .foregroundStyle(RobotPalette.danger)
            Text(drive.title)
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.text)
                .fixedSize(horizontal: false, vertical: true)
        }
        Label(MapActionBarInterruptedDrive.emergencyNote, systemImage: "hand.raised.fill")
            .font(.caption)
            .foregroundStyle(RobotPalette.danger)
            .fixedSize(horizontal: false, vertical: true)
        if let problem = drive.requestProblem {
            Label(problem, systemImage: "questionmark.circle")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
        if let paused = drive.pausedEditor {
            barPausedEditor(paused)
        }
    }

    /// Offener Raumeditor während einer Raumfahrt: pausiert (Tippen auf die
    /// Karte ändert nichts, gespeichert wird nichts); „Verwerfen“ beendet ihn
    /// ohne Speichern.
    private func barPausedEditor(_ title: String) -> some View {
        HStack(alignment: .center, spacing: 9) {
            Label(MapActionBarPolicy.pausedEditorText(title), systemImage: "pause.circle")
                .font(.caption)
                .foregroundStyle(RobotPalette.muted)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            Button("Verwerfen") {
                noteMapInteraction()
                resetRoomEditor()
            }
            .buttonStyle(.bordered)
        }
    }

    @ViewBuilder
    private func barDriveRequest(_ notice: MapDriveRequestNotice) -> some View {
        switch notice {
        case let .waiting(text):
            HStack(spacing: 8) {
                ProgressView()
                    .tint(RobotPalette.accent)
                Text(text)
                    .font(.subheadline)
                    .foregroundStyle(RobotPalette.text)
                    .fixedSize(horizontal: false, vertical: true)
            }
        case let .problem(text, _):
            Label(text, systemImage: "xmark.octagon.fill")
                .font(.subheadline)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    /// b. Fahrt eben beendet.
    @ViewBuilder
    private func barDriveFinished(_ outcome: RoomDriveOutcome) -> some View {
        switch outcome.result {
        case .arrived:
            Label(outcome.text, systemImage: "checkmark.circle.fill")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.success)
                .fixedSize(horizontal: false, vertical: true)
        case .canceled:
            Label(outcome.text, systemImage: "stop.circle.fill")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.highlight)
                .fixedSize(horizontal: false, vertical: true)
        case .failed:
            Label(outcome.text, systemImage: "xmark.octagon.fill")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    /// d. Ergebnis des Speicherns.
    @ViewBuilder
    private func barWriteResult(_ feedback: MapWriteFeedback) -> some View {
        switch feedback.phase {
        case .saving, .succeeded:
            Label(feedback.text, systemImage: "checkmark.circle.fill")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.success)
                .fixedSize(horizontal: false, vertical: true)
        case .failed:
            Label(feedback.text, systemImage: "xmark.octagon.fill")
                .font(.subheadline)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        case .unknown:
            Label(feedback.text, systemImage: "questionmark.circle")
                .font(.subheadline)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    /// e. Neuer Raum, Schritt 1: Fläche markieren.
    @ViewBuilder
    private func barDrawing(_ drawing: MapActionBarDrawing) -> some View {
        Text(MapActionBarDrawing.title)
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(RobotPalette.text)
        Text(MapActionBarDrawing.instruction)
            .font(.caption)
            .foregroundStyle(RobotPalette.muted)
            .fixedSize(horizontal: false, vertical: true)
        Text(drawing.countText)
            .font(.caption.monospacedDigit().weight(.semibold))
            .foregroundStyle(RobotPalette.text)
        if let error = drawing.error {
            Label(error, systemImage: "exclamationmark.triangle.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
        // Dieselben Knöpfe und Sperrregeln wie oben unter „Räume“.
        HStack(spacing: 9) {
            Button("Abbrechen") {
                noteMapInteraction()
                resetRoomEditor()
            }
            .buttonStyle(.bordered)
            Button {
                noteMapInteraction()
                undoLastRoomPoint()
            } label: {
                Label("Rückgängig", systemImage: "arrow.uturn.backward")
            }
            .buttonStyle(.bordered)
            .disabled(drawing.pointCount == 0)
            Spacer(minLength: 0)
            Button("Weiter") {
                noteMapInteraction()
                continueToRoomDetails()
                if roomEditorPhase == .details {
                    // Der Name steht oben unter „Räume“.
                    requestRoomsScroll()
                }
            }
            .buttonStyle(.borderedProminent)
            .tint(RobotPalette.accent)
            .disabled(!SemanticGeometry.isSimplePolygon(roomPoints))
        }
    }

    /// e. Neuer Raum, Schritt 2: Der Name steht oben unter „Räume“; ein
    /// Tippen scrollt dorthin.
    @ViewBuilder
    private var barNaming: some View {
        Label(MapActionBarPolicy.namingRoomText, systemImage: "character.cursor.ibeam")
            .font(.caption)
            .foregroundStyle(RobotPalette.muted)
            .fixedSize(horizontal: false, vertical: true)
        Button {
            requestRoomsScroll()
        } label: {
            Label("Nach oben zum Namen", systemImage: "arrow.up.circle")
        }
        .buttonStyle(.bordered)
    }

    /// e. Fahrziel auf der Karte wählen (gespeicherter Raum oder Schritt 3).
    @ViewBuilder
    private func barGoalChoice(_ choice: MapActionBarGoalChoice) -> some View {
        Text(choice.title)
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(RobotPalette.text)
        Text(choice.instruction)
            .font(.caption)
            .foregroundStyle(choice.pointChosen ? RobotPalette.text : RobotPalette.muted)
            .fixedSize(horizontal: false, vertical: true)
        if let error = choice.error {
            Label(error, systemImage: "exclamationmark.triangle.fill")
                .font(.caption.weight(.semibold))
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
        if let blocked = choice.editBlockedReason {
            Label(blocked, systemImage: "lock.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.highlight)
                .fixedSize(horizontal: false, vertical: true)
        }
        if choice.pointChosen {
            yawSlider
        }
        if choice.isNewRoom {
            if choice.pointChosen {
                Button {
                    noteMapInteraction()
                    saveRoom()
                } label: {
                    Label("Mit Fahrziel speichern", systemImage: "checkmark")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(RobotPalette.accent)
                .disabled(navigationGoal == nil || !canSaveRoom)
            }
            HStack(spacing: 9) {
                Button("Zurück") {
                    noteMapInteraction()
                    navigationGoal = nil
                    roomEditorPhase = .details
                    roomEditorError = nil
                }
                .buttonStyle(.bordered)
                Spacer(minLength: 0)
                Button("Ohne Fahrziel speichern") {
                    noteMapInteraction()
                    navigationGoal = nil
                    saveRoom()
                }
                .buttonStyle(.bordered)
                .disabled(!canSaveRoom)
            }
        } else {
            if choice.pointChosen {
                Button {
                    noteMapInteraction()
                    saveRoomGoalFromMap()
                } label: {
                    Label("Fahrziel speichern", systemImage: "checkmark")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(RobotPalette.accent)
                .disabled(
                    navigationGoal == nil || roomEditBlockedReason != nil ||
                        mapController.semanticWriteState.isPending
                )
            }
            Button("Abbrechen") {
                noteMapInteraction()
                resetRoomEditor()
            }
            .buttonStyle(.bordered)
        }
    }

    /// f. Angetippter Raum: Fahrziel, „Fahrziel setzen“, „Hinfahren“.
    @ViewBuilder
    private func barRoom(_ room: MapActionBarRoom) -> some View {
        Text(room.title)
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(goalIssueColor(room.goal))
            .fixedSize(horizontal: false, vertical: true)
        if room.goalChoicesOpen {
            Text(room.goalChoicesTitle)
                .font(.caption.weight(.semibold))
                .foregroundStyle(RobotPalette.text)
            Button {
                noteMapInteraction()
                if let target = displayedRoom(id: room.roomID) {
                    setNavigationGoalFromRobotPose(for: target)
                }
            } label: {
                Label("Hier, wo Amadeus steht", systemImage: "location.circle")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .tint(RobotPalette.accent)
            .disabled(room.editBlockedReason != nil)
            Text(robotPositionHint)
                .font(.caption2)
                .foregroundStyle(RobotPalette.muted)
                .fixedSize(horizontal: false, vertical: true)
            Button {
                if let target = displayedRoom(id: room.roomID) {
                    beginGoalEditing(for: target)
                }
            } label: {
                Label("Auf der Karte wählen", systemImage: "hand.tap")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
            .disabled(room.editBlockedReason != nil)
            Button("Abbrechen") {
                noteMapInteraction()
                barGoalChoiceRoomID = nil
            }
            .buttonStyle(.bordered)
        } else {
            HStack(spacing: 9) {
                if room.drive == .notOffered {
                    Button {
                        openBarGoalChoice(for: room)
                    } label: {
                        Label("Fahrziel setzen", systemImage: "mappin.and.ellipse")
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(RobotPalette.accent)
                    .disabled(room.editBlockedReason != nil)
                } else {
                    Button {
                        openBarGoalChoice(for: room)
                    } label: {
                        Label("Fahrziel setzen", systemImage: "mappin.and.ellipse")
                    }
                    .buttonStyle(.bordered)
                    .disabled(room.editBlockedReason != nil)
                    Spacer(minLength: 0)
                    Button {
                        noteMapInteraction()
                        barRoomToDrive = displayedRoom(id: room.roomID)
                    } label: {
                        Label("Hinfahren", systemImage: "location.fill")
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(RobotPalette.accent)
                    .disabled(room.drive != .ready)
                    .accessibilityLabel("Zu \(room.roomName) fahren")
                }
            }
            if case let .blocked(reason) = room.drive {
                Label(reason, systemImage: "lock.fill")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        if let blocked = room.editBlockedReason {
            Label(blocked, systemImage: "lock.trianglebadge.exclamationmark")
                .font(.caption)
                .foregroundStyle(RobotPalette.highlight)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func goalIssueColor(_ goal: MapActionBarRoom.Goal) -> Color {
        if case .issue = goal {
            return RobotPalette.highlight
        }
        return RobotPalette.text
    }

    private func openBarGoalChoice(for room: MapActionBarRoom) {
        noteMapInteraction()
        roomEditorError = nil
        barGoalChoiceRoomID = room.roomID
    }

    private func displayedRoom(id: String) -> SemanticRoom? {
        mapController.displayedRooms.first { $0.id == id }
    }

    @ViewBuilder
    private var mapInformation: some View {
        if let map = mapController.map {
            RobotCard {
                VStack(alignment: .leading, spacing: 12) {
                    HStack {
                        Label("Kartendaten", systemImage: "ruler")
                            .font(.subheadline.weight(.semibold))
                        Spacer()
                        if let date = mapController.lastMapReceivedAt {
                            Text(
                                mapController.streamState.isLive
                                    ? "Empfangen \(date.formatted(date: .omitted, time: .standard))"
                                    : "Offline-Stand \(date.formatted(date: .abbreviated, time: .shortened))"
                            )
                                .font(.caption2.monospacedDigit())
                                .foregroundStyle(RobotPalette.muted)
                        }
                    }

                    HStack(alignment: .top, spacing: 12) {
                        mapValue(
                            title: "Größe",
                            value: String(
                                format: "%.1f × %.1f m",
                                Double(map.width) * map.resolution,
                                Double(map.height) * map.resolution
                            )
                        )
                        Divider().overlay(RobotPalette.line)
                        mapValue(
                            title: "Auflösung",
                            value: String(format: "%.1f cm", map.resolution * 100)
                        )
                        Divider().overlay(RobotPalette.line)
                        mapValue(
                            title: "Koordinaten",
                            value: map.frameID.isEmpty ? "map" : map.frameID
                        )
                    }

                    HStack(spacing: 14) {
                        legendItem(color: Color(white: 0.94), text: "frei")
                        legendItem(color: Color(white: 0.10), text: "belegt")
                        legendItem(color: Color(white: 0.48), text: "unbekannt")
                    }
                    .accessibilityElement(children: .combine)
                    .accessibilityLabel("Legende: frei, belegt und unbekannt")
                }
            }
        } else {
            RobotCard {
                VStack(spacing: 10) {
                    Image(systemName: "map")
                        .font(.largeTitle)
                        .foregroundStyle(RobotPalette.muted)
                    Text("Noch keine Karte empfangen")
                        .font(.headline)
                    Text(
                        "Sobald die Roboter-Software eine OccupancyGrid-Karte auf /map "
                            + "veröffentlicht, erscheint sie automatisch hier."
                    )
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
                    .multilineTextAlignment(.center)
                }
                .frame(maxWidth: .infinity)
            }
        }
    }

    /// Wer kann jetzt senden (MapEmergencyStopPolicy.presentation): zuerst
    /// die Kartenverbindung, sonst die Steuerverbindung; kann keine senden,
    /// wurde aber ein Sicherheitsknoten gesehen, der gesperrte NOT-AUS;
    /// sonst der Hinweis der Handkartierung.
    private var emergencyPresentation: MapEmergencyStopPresentation {
        MapEmergencyStopPolicy.presentation(
            mapCanSend: mapController.canSendEmergencyRequest,
            controlCanSend: robotController.canSendEmergencyRequest &&
                robotController.estopReceiverSeen,
            mapReceiverSeen: mapController.estopReceiverSeen,
            controlReceiverSeen: robotController.estopReceiverRemembered
        )
    }

    /// In der Liste steht nur noch der Hinweis, wenn kein Sicherheitsknoten
    /// gesehen wurde (Handkartierung); jeder NOT-AUS-Knopf und der gesperrte
    /// NOT-AUS stehen fest am unteren Rand (emergencyStopBar).
    @ViewBuilder
    private var emergencySection: some View {
        if emergencyPresentation == .unavailableNotice {
            EmergencyStopUnavailableNotice()
        }
    }

    /// NOT-AUS fest am unteren Rand. Ein Tippen löst sofort aus; Freigeben
    /// nur über die Rückfrage und über dieselbe Verbindung. Kann gerade keine
    /// Verbindung senden, steht dort gesperrt „NOT-AUS: keine Verbindung“.
    /// Die App gibt nie selbst frei.
    private var emergencyStopBar: some View {
        VStack(spacing: 6) {
            switch emergencyPresentation {
            case .mapConnection:
                EmergencyStopButton(
                    active: mapController.estopActive,
                    pending: mapController.estopRequestPending,
                    enabled: mapController.canSendEmergencyRequest
                ) {
                    handleEmergencyTap(via: .mapConnection, estopActive: mapController.estopActive)
                }
                emergencyStatusLine(mapSafetyStatus)
            case .controlConnection:
                EmergencyStopButton(
                    active: robotController.estopActive,
                    pending: robotController.estopRequestPending,
                    enabled: robotController.canSendEmergencyRequest
                ) {
                    handleEmergencyTap(via: .controlConnection, estopActive: robotController.estopActive)
                }
                emergencyStatusLine(safetyStatus)
                Text("Sendet über die Steuerverbindung.")
                    .font(.caption2)
                    .foregroundStyle(RobotPalette.muted)
                    .frame(maxWidth: .infinity, alignment: .leading)
            case .noConnection, .unavailableNotice:
                EmergencyStopNoConnectionIndicator()
                emergencyStatusLine(
                    ("Im Notfall: Not-Halt am Roboter.", "hand.raised.fill", RobotPalette.danger)
                )
            }

            if let notice = estopReleaseNotice {
                emergencyNotice(notice)
            }
            if let notice = mapController.estopNotice {
                emergencyNotice(notice)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 8)
        .frame(maxWidth: 760)
        .frame(maxWidth: .infinity)
        .background(RobotPalette.background.opacity(0.97))
        .overlay(alignment: .top) {
            Rectangle()
                .fill(RobotPalette.line)
                .frame(height: 1)
        }
    }

    private func emergencyStatusLine(
        _ status: (text: String, icon: String, color: Color)
    ) -> some View {
        HStack(spacing: 5) {
            Image(systemName: status.icon)
            Text(status.text)
        }
        .font(.caption)
        .foregroundStyle(status.color)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func emergencyNotice(_ notice: String) -> some View {
        Text(notice)
            .font(.caption2)
            .foregroundStyle(RobotPalette.danger)
            .frame(maxWidth: .infinity, alignment: .leading)
            .fixedSize(horizontal: false, vertical: true)
    }

    private var safetyFootnote: some View {
        Label(
            mapController.roomDriveModeDetected
                ? "\(drivingRule) "
                    + "Der Software-Not-Aus ersetzt nicht den Hardware-Not-Aus."
                : "Die Kartenansicht steuert keine Navigation. "
                    + "Der Software-Not-Aus ersetzt nicht den Hardware-Not-Aus.",
            systemImage: "exclamationmark.shield.fill"
        )
        .font(.caption2)
        .foregroundStyle(RobotPalette.muted)
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 2)
    }

    /// Wann Amadeus in der Raumfahrt losfährt. Einen zweiten Weg gibt es erst
    /// mit eingerichtetem KI-Rechner.
    private var drivingRule: String {
        textOrder.endpoint == nil
            ? "Gefahren wird nur nach „Hinfahren“ und Bestätigung."
            : "Gefahren wird nur nach „Hinfahren“ und Bestätigung oder nach „Fahren“ "
                + "bei einem Vorschlag der KI."
    }

    /// Karte „Auftrag in Worten“: in der Raumfahrt und nur mit eingerichtetem
    /// KI-Rechner. Reißt die Verbindung ab, bleibt sie stehen, solange sie
    /// noch sagt, warum der Auftrag zu Ende ist, oder jemand gerade tippt.
    private var showsTextOrderCard: Bool {
        guard textOrder.endpoint != nil else { return false }
        if mapController.roomDriveModeDetected {
            return true
        }
        return !mapController.mappingServiceDetected &&
            (textOrder.flow.phase != .idle || !textOrderDraft.order.isEmpty)
    }

    /// Schiebt die Tastatur den NOT-AUS nach oben, während ein Auftrag getippt
    /// wird, kommt die Karte darüber ins Bild; sonst läge „KI fragen“ dahinter.
    /// Erst hier steht fest, wie viel Platz bleibt: Auf einem trägen Gerät
    /// rückt die Ansicht erst nach, wenn iOS die Tastatur längst gemeldet hat.
    private var keyboardWatcher: some View {
        GeometryReader { bar in
            Color.clear
                .onChange(of: bar.frame(in: .global).minY) { _ in
                    if isTypingTextOrder {
                        textOrderScrollRequest += 1
                    }
                }
        }
    }

    /// Holt die Karte „Auftrag in Worten“ ins Bild. Bei einem Vorschlag ist auf
    /// der Karte dieser Raum hervorgehoben, nicht mehr der zuletzt angetippte.
    private func bringTextOrderIntoView(_ attention: TextOrderCard.Attention) {
        if attention == .proposal, roomEditorPhase == .inactive {
            selectedRoomID = nil
        }
        textOrderScrollRequest += 1
    }

    private var mapSubtitle: String {
        guard let map = mapController.map else {
            return "Live-Ansicht des ROS-Topics /map"
        }
        let source = mapController.streamState.isLive
            ? "Live-Karte"
            : "gespeicherter Offline-Stand"
        return "\(map.width) × \(map.height) Zellen · \(source)"
    }

    private var mapStatusTone: StatusPill.Tone {
        switch mapController.streamState {
        case .live:
            return .success
        case .waitingForMap, .connecting, .waitingToReconnect:
            return .warning
        case .inactive:
            return .neutral
        case .failed:
            return .error
        }
    }

    private var safetyStatus: (text: String, icon: String, color: Color) {
        guard robotController.connectionState.isConnected else {
            return ("Software-Not-Aus offline", "wifi.slash", RobotPalette.danger)
        }
        guard robotController.estopIsFresh, let active = robotController.estopActive else {
            return ("Warte auf Sicherheitsstatus", "questionmark.circle", RobotPalette.highlight)
        }
        return active
            ? ("Software-Not-Aus ist aktiv", "exclamationmark.octagon.fill", RobotPalette.danger)
            : ("Sicherheitsstatus frei", "checkmark.shield.fill", RobotPalette.success)
    }

    private var mapSafetyStatus: (text: String, icon: String, color: Color) {
        let status = mapController.emergencyStopStatus
        switch status {
        case .offline:
            return (status.text, "wifi.slash", RobotPalette.danger)
        case .waiting:
            return (status.text, "questionmark.circle", RobotPalette.highlight)
        case .active:
            return (status.text, "exclamationmark.octagon.fill", RobotPalette.danger)
        case .clear:
            return (status.text, "checkmark.shield.fill", RobotPalette.success)
        }
    }

    private func mapValue(title: String, value: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(title)
                .font(.caption2)
                .foregroundStyle(RobotPalette.muted)
            Text(value)
                .font(.caption.weight(.semibold))
                .foregroundStyle(RobotPalette.text)
                .lineLimit(2)
                .minimumScaleFactor(0.7)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func legendItem(color: Color, text: String) -> some View {
        HStack(spacing: 5) {
            RoundedRectangle(cornerRadius: 2)
                .fill(color)
                .frame(width: 14, height: 14)
                .overlay {
                    RoundedRectangle(cornerRadius: 2)
                        .stroke(RobotPalette.line, lineWidth: 1)
                }
            Text(text)
                .font(.caption2)
                .foregroundStyle(RobotPalette.muted)
        }
    }

    private var goalEditRoom: SemanticRoom? {
        guard let goalEditRoomID else { return nil }
        return mapController.displayedRooms.first { $0.id == goalEditRoomID }
    }

    private func beginRoomEditing() {
        noteMapInteraction()
        // Während einer Raumfahrt (oder ohne gültige Kartenbindung) nicht:
        // Der Grund steht unter „Räume“.
        if let reason = roomEditBlockedReason {
            roomEditorError = reason
            warningHaptic()
            return
        }
        selectedRoomID = nil
        goalEditRoomID = nil
        goalChoiceRoomID = nil
        barGoalChoiceRoomID = nil
        roomName = ""
        roomPoints = []
        navigationGoal = nil
        navigationYaw = 0
        roomEditorError = nil
        roomEditorPhase = .polygon
        requestMapScroll()
    }

    /// „Auf der Karte wählen“ (Raumliste oder Kartenleiste): wie Schritt 3 des
    /// Raumeditors, für einen gespeicherten Raum. Kein Punkt ist vorgewählt:
    /// Erst ein Tippen auf die Karte wählt ihn; das gespeicherte Ziel bleibt
    /// als Pfeil des Raums sichtbar, seine Blickrichtung ist der Ausgangswert.
    private func beginGoalEditing(for room: SemanticRoom) {
        noteMapInteraction()
        // Während einer Raumfahrt (oder ohne gültige Kartenbindung) nicht:
        // Grund in der Kartenleiste und unter „Räume“.
        if let reason = roomEditBlockedReason {
            reportGoalProblem(reason, kind: .setGoal, roomName: room.name)
            return
        }
        goalChoiceRoomID = nil
        barGoalChoiceRoomID = nil
        selectedRoomID = room.id
        goalEditRoomID = room.id
        roomName = ""
        roomPoints = []
        navigationGoal = nil
        navigationYaw = room.navigationGoal?.yaw ?? 0
        roomEditorError = nil
        roomEditorPhase = .roomGoal
        requestMapScroll()
    }

    private func resetRoomEditor() {
        roomEditorPhase = .inactive
        roomName = ""
        roomPoints = []
        navigationGoal = nil
        navigationYaw = 0
        roomEditorError = nil
        goalEditRoomID = nil
        goalChoiceRoomID = nil
        barGoalChoiceRoomID = nil
    }

    /// Verwirft den Entwurf ohne Zutun des Menschen (z. B. neue Kartenbasis):
    /// Der Grund steht unter „Räume“ und 10 s in der Kartenleiste, wo eben
    /// noch der Editor stand; dazu eine Warn-Vibration.
    private func cancelRoomEditing(message: String) {
        resetRoomEditor()
        roomEditorError = message
        editorNotice = MapActionBarNotice(text: message, at: Date())
        warningHaptic()
    }

    /// Neuer Raum, Schritt 1: letzten Eckpunkt entfernen.
    private func undoLastRoomPoint() {
        if !roomPoints.isEmpty {
            roomPoints.removeLast()
        }
        roomEditorError = nil
    }

    /// Neuer Raum, Schritt 1 → 2: nur mit einer gültigen Fläche.
    private func continueToRoomDetails() {
        guard SemanticGeometry.isSimplePolygon(roomPoints) else {
            roomEditorError = SemanticMapValidationError.invalidPolygon.localizedDescription
            warningHaptic()
            return
        }
        roomEditorPhase = .details
        roomEditorError = nil
    }

    /// Jedes Tippen auf die Karte hat eine sichtbare Folge in der
    /// Kartenleiste: Raum gewählt, Eckpunkt gesetzt, Fahrziel gewählt oder
    /// der Grund, warum nicht (rot, mit Warn-Vibration).
    private func handleMapTap(_ point: MapPoint) {
        guard !mapController.semanticWriteState.isPending else { return }
        noteMapInteraction()
        // Während einer Raumfahrt ist ein offener Editor pausiert (die
        // Kartenleiste sagt es): Tippen ändert nichts am Entwurf.
        if roomEditorPhase != .inactive, mapController.roomEditDriveLockReason != nil {
            warningHaptic()
            return
        }
        switch roomEditorPhase {
        case .inactive:
            let tappedRoomID = mapController.displayedRooms.reversed().first {
                SemanticGeometry.contains(point, in: $0.polygon)
            }?.id
            if let tappedRoomID, tappedRoomID != selectedRoomID {
                selectionHaptic()
            }
            selectedRoomID = tappedRoomID
            goalChoiceRoomID = nil
        case .polygon:
            if let previous = roomPoints.last,
               hypot(point.x - previous.x, point.y - previous.y) < 0.01 {
                roomEditorError = "Der neue Eckpunkt liegt zu nah am vorherigen Punkt."
                warningHaptic()
                return
            }
            roomPoints.append(point)
            roomEditorError = nil
        case .details:
            break
        case .navigationGoal:
            guard SemanticGeometry.strictlyContains(point, in: roomPoints) else {
                roomEditorError = SemanticMapValidationError
                    .navigationGoalOutsideRoom.localizedDescription
                warningHaptic()
                return
            }
            chooseNavigationGoal(point, roomPolygon: roomPoints)
        case .roomGoal:
            guard let room = goalEditRoom else {
                roomEditorError = NavigationGoalProblem.roomUnavailable.localizedDescription
                warningHaptic()
                return
            }
            chooseNavigationGoal(point, roomPolygon: room.polygon)
        }
    }

    /// Übernimmt einen angetippten Zielpunkt nur, wenn er die Prüfung vor dem
    /// Senden besteht (im Raum, in der Karte, mindestens 50 cm frei). Sonst
    /// bleibt der bisherige Punkt, und der Grund steht in der Kartenleiste.
    private func chooseNavigationGoal(_ point: MapPoint, roomPolygon: [MapPoint]) {
        do {
            _ = try mapController.validatedNavigationGoal(
                x: point.x,
                y: point.y,
                yaw: navigationYaw,
                roomPolygon: roomPolygon
            )
            navigationGoal = point
            roomEditorError = nil
            selectionHaptic()
        } catch {
            roomEditorError = error.localizedDescription
            warningHaptic()
        }
    }

    private func saveRoom() {
        noteMapInteraction()
        // Während einer Raumfahrt (oder ohne gültige Kartenbindung) nichts
        // senden; der Knopf ist dann ohnehin gesperrt.
        if let reason = roomEditBlockedReason {
            roomEditorError = reason
            warningHaptic()
            return
        }
        do {
            let colors = [
                "#4FB3A5", "#F2B84B", "#6FA8FF", "#C77DFF",
                "#F57C93", "#70C1B3", "#FF9F68", "#8BC34A"
            ]
            let goal = try navigationGoal.map { point in
                try mapController.validatedNavigationGoal(
                    x: point.x,
                    y: point.y,
                    yaw: navigationYaw,
                    roomPolygon: roomPoints
                )
            }
            let room = try SemanticRoom(
                id: "room-\(UUID().uuidString.lowercased())",
                name: roomName,
                color: colors[mapController.displayedRooms.count % colors.count],
                polygon: roomPoints,
                navigationGoal: goal
            )
            mapController.upsertRoom(room)
            roomEditorError = nil
            startWriteFeedback(kind: .saveRoom, roomName: room.name)
        } catch {
            roomEditorError = error.localizedDescription
            warningHaptic()
        }
    }

    private func saveRoomGoalFromMap() {
        guard let roomID = goalEditRoomID, let point = navigationGoal else { return }
        applyNavigationGoal(
            SemanticNavigationGoal(x: point.x, y: point.y, yaw: navigationYaw),
            toRoomID: roomID,
            roomName: goalEditRoom?.name ?? "Raum"
        )
    }

    /// „Hier, wo Amadeus steht“: Stelle und Blickrichtung der frischen
    /// Position. Ohne Standortbestätigung (Thema nicht verfügbar) erst nach
    /// einer Warnung; im Raumfahrt-Betrieb nur mit bestätigtem Standort.
    /// Jeder Grund, warum nichts gesendet wird, steht in der Kartenleiste.
    private func setNavigationGoalFromRobotPose(for room: SemanticRoom) {
        noteMapInteraction()
        goalChoiceRoomID = nil
        barGoalChoiceRoomID = nil
        // Während einer Raumfahrt bräche das Speichern die Fahrt ab.
        if let reason = roomEditBlockedReason {
            reportGoalProblem(reason, kind: .setGoal, roomName: room.name)
            return
        }
        switch mapController.navigationGoalFromRobotPose() {
        case let .blocked(reason):
            reportGoalProblem(reason, kind: .setGoal, roomName: room.name)
        case let .available(x, y, yaw, confirmed):
            guard SemanticGeometry.strictlyContains(MapPoint(x: x, y: y), in: room.polygon) else {
                reportGoalProblem("Amadeus steht nicht in „\(room.name)“.", kind: .setGoal, roomName: room.name)
                return
            }
            do {
                let goal = try mapController.validatedNavigationGoal(
                    x: x,
                    y: y,
                    yaw: yaw,
                    roomPolygon: room.polygon
                )
                if confirmed {
                    applyNavigationGoal(goal, toRoomID: room.id, roomName: room.name)
                } else {
                    unverifiedPoseGoal = UnverifiedPoseGoal(
                        roomID: room.id,
                        roomName: room.name,
                        goal: goal
                    )
                }
            } catch {
                reportGoalProblem(error.localizedDescription, kind: .setGoal, roomName: room.name)
            }
        }
    }

    /// Sendet das Fahrziel (oder mit `nil` dessen Entfernung) als
    /// `upsert_room` für denselben Raum; die Kartenleiste zeigt „wird
    /// gespeichert …“ und danach das Ergebnis.
    private func applyNavigationGoal(
        _ goal: SemanticNavigationGoal?,
        toRoomID roomID: String,
        roomName: String
    ) {
        noteMapInteraction()
        let kind: MapWriteFeedback.Kind = goal == nil ? .removeGoal : .setGoal
        // Während einer Raumfahrt bräche das Speichern die Fahrt ab; der
        // Controller prüft beim Senden noch einmal.
        if let reason = roomEditBlockedReason {
            reportGoalProblem(reason, kind: kind, roomName: roomName)
            return
        }
        do {
            try mapController.updateNavigationGoal(roomID: roomID, goal: goal)
            roomEditorError = nil
            startWriteFeedback(kind: kind, roomName: roomName)
        } catch {
            reportGoalProblem(error.localizedDescription, kind: kind, roomName: roomName)
        }
    }

    /// Direkt nach dem Aufruf des Controllers: „wird gespeichert …“, oder
    /// sofort der Grund, wenn nichts gesendet wurde.
    private func startWriteFeedback(kind: MapWriteFeedback.Kind, roomName: String) {
        let feedback = MapWriteFeedback.afterRequest(
            kind: kind,
            roomName: roomName,
            observation: mapController.semanticWriteState.mapWriteObservation,
            now: Date()
        )
        writeFeedback = feedback
        if !feedback.isSaving {
            errorHaptic()
        }
    }

    /// Gescheitert, bevor etwas gesendet wurde: Grund in der Kartenleiste
    /// (und wie bisher unter „Räume“), mit Fehler-Vibration.
    private func reportGoalProblem(_ reason: String, kind: MapWriteFeedback.Kind, roomName: String) {
        roomEditorError = reason
        writeFeedback = .failed(kind: kind, roomName: roomName, reason: reason, now: Date())
        errorHaptic()
    }

    /// Ergebnis der laufenden Änderung, sobald der Raumspeicher antwortet;
    /// genau einmal mit Vibration.
    private func updateWriteFeedback(observing observation: MapWriteObservation) {
        guard let current = writeFeedback else { return }
        let next = current.observing(observation, now: Date())
        writeFeedback = next
        guard current.isSaving, let next, !next.isSaving else { return }
        if case .succeeded = next.phase {
            successHaptic()
        } else {
            errorHaptic()
        }
    }

    /// Handlung an Karte, Kartenleiste oder Raumliste: Ältere Meldungen der
    /// Kartenleiste gelten als gesehen. Immer vor dem Teil der Handlung
    /// aufrufen, der selbst eine Meldung erzeugt.
    private func noteMapInteraction() {
        noticesDismissedAt = Date()
    }

    /// Karte samt Kartenleiste ins Bild scrollen.
    private func requestMapScroll() {
        mapScrollRequest &+= 1
    }

    /// Bereich „Räume“ (Name des neuen Raums) ins Bild scrollen.
    private func requestRoomsScroll() {
        roomsScrollRequest &+= 1
    }

    /// Ein Tippen löst sofort aus (ohne Rückfrage). Nur bei frisch
    /// gemeldetem aktivem NOT-AUS dieser Verbindung öffnet es stattdessen die
    /// Rückfrage zum Freigeben.
    private func handleEmergencyTap(
        via connection: MapEmergencyStopPresentation,
        estopActive: Bool?
    ) {
        estopReleaseNotice = nil
        switch MapEmergencyStopPolicy.tapAction(estopActive: estopActive) {
        case .askToRelease:
            estopReleaseTarget = connection
        case .trigger:
            emergencyHaptic()
            switch connection {
            case .mapConnection:
                mapController.requestEstop(active: true)
            case .controlConnection:
                robotController.requestEstop(active: true)
            case .noConnection, .unavailableNotice:
                break
            }
        }
    }

    /// Bestätigte Freigabe: nur über die Verbindung, für die gefragt wurde,
    /// solange sie noch angezeigt wird und dort frisch ein aktiver NOT-AUS
    /// gemeldet ist. Der Controller prüft beim Senden noch einmal.
    private func releaseEstop(confirmedFor target: MapEmergencyStopPresentation) {
        switch MapEmergencyStopPolicy.releaseRoute(
            confirmedFor: target,
            current: emergencyPresentation,
            mapEstopFreshlyActive: mapController.estopIsFresh && mapController.estopActive == true,
            controlEstopFreshlyActive: robotController.estopIsFresh && robotController.estopActive == true
        ) {
        case .mapConnection?:
            mapController.requestEstop(active: false)
        case .controlConnection?:
            robotController.requestEstop(active: false)
        case .noConnection?, .unavailableNotice?, nil:
            estopReleaseNotice = "Freigabe nicht gesendet: Der NOT-AUS-Zustand hat sich inzwischen geändert."
        }
    }

    private func roomColor(_ value: String?) -> Color {
        guard let value,
              value.count == 7,
              let parsed = UInt32(value.dropFirst(), radix: 16) else {
            return RobotPalette.accent
        }
        return Color(hex: parsed)
    }

    private func warningHaptic() {
        UINotificationFeedbackGenerator().notificationOccurred(.warning)
    }

    private func emergencyHaptic() {
        UINotificationFeedbackGenerator().notificationOccurred(.error)
    }

    private func successHaptic() {
        UINotificationFeedbackGenerator().notificationOccurred(.success)
    }

    private func errorHaptic() {
        UINotificationFeedbackGenerator().notificationOccurred(.error)
    }

    private func selectionHaptic() {
        UISelectionFeedbackGenerator().selectionChanged()
    }
}

/// Bereich „Raumfahrt“, nur im Raumfahrt-Betrieb (der Missionsstatus kommt
/// auf der Kartenverbindung an). „Hinfahren“ sendet nach einer Bestätigung
/// genau einmal `go_to_room`, „Fahrt abbrechen“ sendet `cancel`. Gefahren
/// wird nur, wenn der mission_manager den Auftrag annimmt; die App sendet
/// keinen Fahrbefehl.
private struct RoomDriveCard: View {
    @ObservedObject var mapController: RobotMapController

    @State private var roomToDrive: SemanticRoom?

    var body: some View {
        RobotCard {
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 8) {
                    Label("Raumfahrt", systemImage: "location.fill")
                        .font(.subheadline.weight(.semibold))
                    Spacer()
                    StatusPill(text: stateText, tone: stateTone)
                }

                Text(mapController.roomDriveStatusLine)
                    .font(.caption)
                    .foregroundStyle(
                        mapController.missionStatusIsFresh ? RobotPalette.text : RobotPalette.highlight
                    )
                    .lineLimit(2)
                    .frame(maxWidth: .infinity, alignment: .leading)

                if let problem = mapController.missionStatusProblem {
                    Label(problem, systemImage: "exclamationmark.triangle.fill")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.danger)
                        .fixedSize(horizontal: false, vertical: true)
                }

                if mapController.canCancelRoomDrive {
                    Button(role: .destructive) {
                        UINotificationFeedbackGenerator().notificationOccurred(.warning)
                        mapController.cancelRoomDrive()
                    } label: {
                        Label("Fahrt abbrechen", systemImage: "xmark.octagon.fill")
                            .frame(maxWidth: .infinity, minHeight: 36)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(RobotPalette.danger)
                }

                roomButtons

                if let reason = mapController.roomDriveBlockingReason {
                    Label(reason, systemImage: "lock.fill")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.muted)
                        .fixedSize(horizontal: false, vertical: true)
                }

                requestNotice
            }
        }
        .confirmationDialog(
            driveDialogTitle,
            isPresented: Binding(
                get: { roomToDrive != nil },
                set: { if !$0 { roomToDrive = nil } }
            ),
            titleVisibility: .visible,
            presenting: roomToDrive
        ) { room in
            Button("Fahren") {
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                mapController.driveToRoom(id: room.id)
            }
            Button("Abbrechen", role: .cancel) {}
        } message: { _ in
            Text("Amadeus fährt allein zum Fahrziel. NOT-AUS bereithalten.")
        }
    }

    @ViewBuilder
    private var roomButtons: some View {
        if mapController.roomsWithNavigationGoal.isEmpty {
            Text("Noch kein Raum mit Fahrziel. Fahrziel unter „Räume“ setzen.")
                .font(.caption)
                .foregroundStyle(RobotPalette.muted)
                .fixedSize(horizontal: false, vertical: true)
        } else {
            VStack(spacing: 6) {
                ForEach(mapController.roomsWithNavigationGoal) { room in
                    VStack(alignment: .leading, spacing: 5) {
                        HStack(spacing: 10) {
                            Image(systemName: "mappin.circle.fill")
                                .foregroundStyle(RobotPalette.accent)
                            Text(room.name)
                                .font(.subheadline.weight(.semibold))
                                .foregroundStyle(RobotPalette.text)
                                .lineLimit(1)
                            Spacer(minLength: 0)
                            Button {
                                roomToDrive = room
                            } label: {
                                Label("Hinfahren", systemImage: "location.fill")
                            }
                            .buttonStyle(.borderedProminent)
                            .tint(RobotPalette.accent)
                            .disabled(!mapController.canDrive(to: room))
                            .accessibilityLabel("Zu \(room.name) fahren")
                        }
                        // Gespeichertes Fahrziel hält die Prüfung gegen die
                        // Live-Karte nicht mehr ein: gesperrt, mit Grund.
                        if let issue = mapController.storedGoalIssue(for: room) {
                            Label(issue, systemImage: "exclamationmark.triangle.fill")
                                .font(.caption)
                                .foregroundStyle(RobotPalette.highlight)
                                .fixedSize(horizontal: false, vertical: true)
                        } else if let atGoal = mapController.alreadyAtGoalReason(for: room) {
                            // Amadeus steht schon dort: Nav2 meldete sofort
                            // „erreicht“, nichts führe. Gesperrt, mit Grund.
                            Label(atGoal, systemImage: "location.circle")
                                .font(.caption)
                                .foregroundStyle(RobotPalette.muted)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 7)
                    .background(RobotPalette.surfaceRaised)
                    .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
                }
            }
        }
    }

    @ViewBuilder
    private var requestNotice: some View {
        switch mapController.roomDriveRequestState {
        case .idle:
            EmptyView()
        case let .pending(kind):
            HStack(spacing: 8) {
                ProgressView()
                    .tint(RobotPalette.accent)
                Text(pendingText(kind))
                    .font(.caption)
                    .foregroundStyle(RobotPalette.highlight)
            }
        case let .succeeded(message):
            Label(message, systemImage: "checkmark.circle.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.success)
        case let .rejected(message), let .failed(message):
            Label(message, systemImage: "xmark.octagon.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        case let .unconfirmed(message):
            Label(message, systemImage: "questionmark.circle")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private var driveDialogTitle: String {
        guard let room = roomToDrive else { return "" }
        return "Zu „\(room.name)“ fahren?"
    }

    private var stateText: String {
        guard let status = mapController.missionStatus else { return "kein Status" }
        return RoomDrivePolicy.stateLabel(status.state)
    }

    private var stateTone: StatusPill.Tone {
        guard mapController.missionStatusIsFresh,
              let state = mapController.missionStatus?.state else {
            return .neutral
        }
        return .mission(state)
    }

    private func pendingText(_ kind: RoomDriveRequestState.Kind) -> String {
        switch kind {
        case let .drive(roomName):
            return MapDriveRequestNotice.waitingText(driveTo: roomName)
        case .cancel:
            return MapDriveRequestNotice.cancelWaitingText
        }
    }
}

/// Bereich „Wohnung kartografieren“ (Handkartierung). Die App sendet hier nur
/// Befehle an den Kartierdienst am Jetson; gefahren wird allein mit dem
/// DualShock. Kein Fahrbefehl, kein /cmd_vel, kein /joy. Ob mit Antrieb
/// gestartet wird, legt der Start am Jetson fest; die App zeigt es nur an.
private struct HandMappingCard: View {
    private enum Confirmation: Identifiable {
        case finish
        case abort

        var id: Self { self }

        var title: String {
            switch self {
            case .finish:
                return "Karte speichern?"
            case .abort:
                return "Kartierung abbrechen?"
            }
        }

        var message: String {
            switch self {
            case .finish:
                return "Amadeus steht? Die Karte wird gespeichert und die Kartierung beendet."
            case .abort:
                return "Die Kartierung wird ohne Speichern beendet. "
                    + "Die bisher aufgenommene Karte wird nicht gespeichert."
            }
        }

        var confirmTitle: String {
            switch self {
            case .finish:
                return "Speichern und beenden"
            case .abort:
                return "Ohne Speichern abbrechen"
            }
        }

        var cancelTitle: String {
            switch self {
            case .finish:
                return "Zurück"
            case .abort:
                return "Weiter kartieren"
            }
        }

        var isDestructive: Bool {
            self == .abort
        }
    }

    @ObservedObject var mapController: RobotMapController

    @State private var showsStartChecklist = false
    @State private var confirmsStandingStill = false
    @State private var confirmsEmergencyStopReady = false
    @State private var confirmsControllerOn = false
    @State private var confirmation: Confirmation?

    var body: some View {
        RobotCard {
            VStack(alignment: .leading, spacing: 12) {
                Label("Wohnung kartografieren", systemImage: "gamecontroller.fill")
                    .font(.subheadline.weight(.semibold))

                statusContent

                if showsStartChecklist {
                    startChecklist
                } else {
                    actionButtons
                }

                requestNotice
            }
        }
        .alert(
            confirmation?.title ?? "",
            isPresented: Binding(
                get: { confirmation != nil },
                set: { if !$0 { confirmation = nil } }
            ),
            presenting: confirmation
        ) { item in
            Button(item.cancelTitle, role: .cancel) {}
            Button(item.confirmTitle, role: item.isDestructive ? ButtonRole.destructive : nil) {
                confirm(item)
            }
        } message: { item in
            Text(item.message)
        }
        .onChange(of: mapController.canSendMappingServiceCommand(.start)) { allowed in
            // Bietet der Kartierdienst den Start nicht mehr an (oder meldet
            // er sich nicht), muss der Mensch neu bestätigen.
            if !allowed {
                resetStartChecklist()
            }
        }
    }

    @ViewBuilder
    private var statusContent: some View {
        if let status = mapController.mappingServiceStatus,
           mapController.mappingServiceStatusIsFresh {
            HStack(spacing: 8) {
                StatusPill(text: stateLabel(status), tone: stateTone(status))
                StatusPill(
                    text: status.driveEnabled ? "mit Antrieb" : "ohne Antrieb",
                    tone: status.driveEnabled ? .warning : .neutral
                )
                Spacer(minLength: 0)
            }

            Text(status.text)
                .font(.subheadline)
                .foregroundStyle(statusTextColor(status))
                .fixedSize(horizontal: false, vertical: true)

            if let checkLine = status.notReadyCheckLine {
                Text(checkLine)
                    .font(.caption2)
                    .foregroundStyle(RobotPalette.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } else if let status = mapController.mappingServiceStatus,
                  let receivedAt = mapController.mappingServiceStatusReceivedAt {
            Label(
                "Keine aktuelle Meldung des Kartierdienstes (zuletzt "
                    + receivedAt.formatted(date: .omitted, time: .standard)
                    + "). Knöpfe gesperrt.",
                systemImage: "clock.badge.exclamationmark"
            )
            .font(.caption)
            .foregroundStyle(RobotPalette.highlight)
            .fixedSize(horizontal: false, vertical: true)

            Text("Zuletzt gemeldet: \(status.text)")
                .font(.caption2)
                .foregroundStyle(RobotPalette.muted)
                .fixedSize(horizontal: false, vertical: true)
        } else if let problem = mapController.mappingServiceStatusProblem {
            Label(problem + " Knöpfe gesperrt.", systemImage: "exclamationmark.triangle.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        } else {
            Label(
                mapController.mappingServiceDetected
                    ? "Keine Verbindung zum Kartierdienst – die Kartierung kann weiterlaufen. "
                        + "Anhalten: Steuerkreuz loslassen; im Notfall Not-Halt am Roboter."
                    : "Kartierdienst nicht erreichbar – läuft der App-Betrieb am Roboter?",
                systemImage: "wifi.slash"
            )
            .font(.caption)
            .foregroundStyle(RobotPalette.muted)
            .fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder
    private var actionButtons: some View {
        if mapController.canSendMappingServiceCommand(.start) {
            Button {
                resetStartChecklist()
                showsStartChecklist = true
            } label: {
                Label(MappingServiceCommand.start.displayName, systemImage: "play.fill")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .tint(RobotPalette.accent)
        }

        if mapController.canSendMappingServiceCommand(.finish) {
            Button {
                confirmation = .finish
            } label: {
                Label(MappingServiceCommand.finish.displayName, systemImage: "checkmark.circle.fill")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .tint(RobotPalette.success)
        }

        if mapController.canSendMappingServiceCommand(.abort) {
            Button(role: .destructive) {
                confirmation = .abort
            } label: {
                Label(MappingServiceCommand.abort.displayName, systemImage: "xmark.circle")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
        }

        if mapController.canSendMappingServiceCommand(.closeMap) {
            Button {
                mapController.requestMappingMapClose()
            } label: {
                Label(MappingServiceCommand.closeMap.displayName, systemImage: "xmark.rectangle")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
        }
    }

    private var startChecklist: some View {
        VStack(alignment: .leading, spacing: 11) {
            Text("Vor dem Start bestätigen")
                .font(.caption.weight(.semibold))
            Toggle(isOn: $confirmsStandingStill) {
                Text("Amadeus steht still und wird nicht bewegt, bis „Bereit zum Fahren“ bzw. „Bereit (ohne Antrieb)“ erscheint.")
                    .font(.caption)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Toggle(isOn: $confirmsEmergencyStopReady) {
                Text("Der Not-Halt am Roboter ist gelöst und in Reichweite.")
                    .font(.caption)
                    .fixedSize(horizontal: false, vertical: true)
            }
            Toggle(isOn: $confirmsControllerOn) {
                Text("Der DualShock ist eingeschaltet.")
                    .font(.caption)
                    .fixedSize(horizontal: false, vertical: true)
            }
            HStack(spacing: 9) {
                Button("Zurück") {
                    resetStartChecklist()
                }
                .buttonStyle(.bordered)
                Spacer()
                Button("Bestätigen") {
                    let confirmed = allStartConditionsConfirmed
                    resetStartChecklist()
                    mapController.requestMappingStart(confirmedStandingStill: confirmed)
                }
                .buttonStyle(.borderedProminent)
                .tint(RobotPalette.accent)
                .disabled(
                    !allStartConditionsConfirmed ||
                        !mapController.canSendMappingServiceCommand(.start)
                )
            }
        }
        .tint(RobotPalette.accent)
    }

    @ViewBuilder
    private var requestNotice: some View {
        switch mapController.mappingServiceRequestState {
        case let .pending(command):
            HStack(spacing: 8) {
                ProgressView()
                    .tint(RobotPalette.accent)
                Text("„\(command.displayName)“ gesendet – warte auf den Kartierdienst …")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.highlight)
            }
        case let .succeeded(message):
            Label(message, systemImage: "checkmark.circle.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.success)
        case let .failed(message):
            Label(message, systemImage: "xmark.octagon.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
        case let .statusUnknown(message):
            Label(message, systemImage: "questionmark.circle")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
        case .idle:
            EmptyView()
        }
    }

    private var allStartConditionsConfirmed: Bool {
        confirmsStandingStill && confirmsEmergencyStopReady && confirmsControllerOn
    }

    private func resetStartChecklist() {
        showsStartChecklist = false
        confirmsStandingStill = false
        confirmsEmergencyStopReady = false
        confirmsControllerOn = false
    }

    private func confirm(_ item: Confirmation) {
        switch item {
        case .finish:
            mapController.requestMappingFinish()
        case .abort:
            mapController.requestMappingAbort()
        }
    }

    private func stateLabel(_ status: MappingServiceStatus) -> String {
        switch status.state {
        case .ready:
            return "bereit"
        case .starting:
            return "startet"
        case .mapping:
            guard status.readyToDrive else { return "NICHT BEREIT" }
            return status.driveEnabled ? "Bereit zum Fahren" : "Bereit (ohne Antrieb)"
        case .saving:
            return "speichert"
        case .stopping:
            return "wird beendet"
        case .providingMap:
            return "stellt bereit"
        case .mapProvided:
            return "Karte bereit"
        case .failed:
            return "Fehler"
        }
    }

    private func stateTone(_ status: MappingServiceStatus) -> StatusPill.Tone {
        switch status.state {
        case .ready:
            return .neutral
        case .starting, .saving, .stopping, .providingMap:
            return .warning
        case .mapping:
            return status.readyToDrive ? .success : .error
        case .mapProvided:
            return .success
        case .failed:
            return .error
        }
    }

    private func statusTextColor(_ status: MappingServiceStatus) -> Color {
        switch status.state {
        case .failed:
            return RobotPalette.danger
        case .mapping where !status.readyToDrive:
            return RobotPalette.danger
        default:
            return RobotPalette.text
        }
    }
}

private struct RobotMapCanvas: View {
    let image: CGImage?
    let map: RobotMapSnapshot?
    let rooms: [SemanticRoom]
    let selectedRoomID: String?
    let draftPoints: [MapPoint]
    let draftNavigationGoal: MapPoint?
    let draftNavigationYaw: Double
    /// Amadeus als Punkt (nur frische Position im Frame der Live-Karte).
    let robotMarker: RobotPoseMarkerState
    let editorIsActive: Bool
    let onMapTap: (MapPoint) -> Void
    let contentID: String
    let showsOfflineOverlay: Bool

    @State private var scale: CGFloat = 1
    @State private var offset: CGSize = .zero
    @State private var rotation: Angle = .zero
    @GestureState private var gestureScale: CGFloat = 1
    @GestureState private var gestureOffset: CGSize = .zero
    @GestureState private var gestureRotation: Angle = .zero

    private var displayedScale: CGFloat {
        min(8, max(1, scale * gestureScale))
    }

    private var displayedRotation: Angle {
        Angle(radians: rotation.radians + gestureRotation.radians)
    }

    var body: some View {
        GeometryReader { proxy in
            ZStack {
                Color(hex: 0x0A0D10)

                if let image {
                    Image(image, scale: 1, label: Text("Wohnungskarte"))
                        .resizable()
                        .interpolation(.none)
                        .aspectRatio(contentMode: .fit)
                        .scaleEffect(displayedScale)
                        .rotationEffect(displayedRotation)
                        .offset(
                            x: offset.width + gestureOffset.width,
                            y: offset.height + gestureOffset.height
                        )
                    semanticOverlay(in: proxy.size)
                } else {
                    VStack(spacing: 10) {
                        ProgressView()
                            .tint(RobotPalette.accent)
                        Text("Warte auf Kartendaten …")
                            .font(.caption)
                            .foregroundStyle(RobotPalette.muted)
                    }
                }

                if showsOfflineOverlay {
                    VStack {
                        HStack {
                            Label("NICHT LIVE", systemImage: "wifi.slash")
                                .font(.caption.weight(.heavy))
                                .foregroundStyle(.white)
                                .padding(.horizontal, 9)
                                .frame(minHeight: 28)
                                .background(RobotPalette.danger.opacity(0.9))
                                .clipShape(Capsule())
                            Spacer()
                        }
                        Spacer()
                    }
                    .padding(10)
                }

                if let caption = robotMarker.caption {
                    VStack {
                        HStack {
                            Spacer()
                            robotCaption(caption)
                        }
                        Spacer()
                    }
                    .padding(10)
                    .allowsHitTesting(false)
                }

            }
            .contentShape(Rectangle())
            .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
            .overlay {
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .stroke(RobotPalette.line, lineWidth: 1)
            }
            .gesture(combinedGesture(in: proxy.size))
            .simultaneousGesture(
                SpatialTapGesture()
                    .onEnded { value in
                        guard let transform = viewportTransform(in: proxy.size),
                              let point = transform.mapPoint(
                                forScreenPoint: ViewportPoint(
                                    x: value.location.x,
                                    y: value.location.y
                                )
                              ) else {
                            return
                        }
                        onMapTap(point)
                    }
            )
            .onTapGesture(count: 2) {
                guard !editorIsActive else { return }
                withAnimation(.easeOut(duration: 0.2)) {
                    scale = 1
                    offset = .zero
                    rotation = .zero
                }
            }
            .onChange(of: contentID) { _ in
                scale = 1
                offset = .zero
                rotation = .zero
            }
        }
    }

    private func semanticOverlay(in size: CGSize) -> some View {
        Canvas { context, canvasSize in
            guard let transform = viewportTransform(in: canvasSize) else { return }

            for room in rooms {
                let path = polygonPath(room.polygon, transform: transform)
                let color = roomColor(room.color)
                context.fill(path, with: .color(color.opacity(0.22)))
                context.stroke(
                    path,
                    with: .color(
                        room.id == selectedRoomID ? Color.white : color
                    ),
                    lineWidth: room.id == selectedRoomID ? 3 : 1.5
                )

                if let navigationGoal = room.navigationGoal {
                    let goal = transform.screenPoint(for: navigationGoal.point)
                    // Blickrichtung des Fahrziels als Pfeil fester Größe.
                    if let direction = transform.screenDirection(
                        at: navigationGoal.point,
                        yaw: navigationGoal.yaw
                    ) {
                        let arrow = headingArrow(
                            from: CGPoint(x: goal.x, y: goal.y),
                            direction: direction,
                            startOffset: 5,
                            length: 16,
                            headLength: 6,
                            headHalfWidth: 4.5
                        )
                        context.stroke(
                            arrow.shaft,
                            with: .color(.black.opacity(0.5)),
                            style: StrokeStyle(lineWidth: 4, lineCap: .round)
                        )
                        context.stroke(
                            arrow.shaft,
                            with: .color(color),
                            style: StrokeStyle(lineWidth: 2, lineCap: .round)
                        )
                        context.fill(arrow.head, with: .color(color))
                        context.stroke(arrow.head, with: .color(.white), lineWidth: 1)
                    }
                    let goalRect = CGRect(
                        x: goal.x - 5,
                        y: goal.y - 5,
                        width: 10,
                        height: 10
                    )
                    context.fill(Path(ellipseIn: goalRect), with: .color(color))
                    context.stroke(
                        Path(ellipseIn: goalRect),
                        with: .color(.white),
                        lineWidth: 1.5
                    )
                }

                if let center = polygonCenter(room.polygon, transform: transform) {
                    context.draw(
                        Text(room.name)
                            .font(.caption2.weight(.bold))
                            .foregroundColor(.white),
                        at: center
                    )
                }
            }

            if !draftPoints.isEmpty {
                var draftPath = Path()
                let first = transform.screenPoint(for: draftPoints[0])
                draftPath.move(to: CGPoint(x: first.x, y: first.y))
                for point in draftPoints.dropFirst() {
                    let screen = transform.screenPoint(for: point)
                    draftPath.addLine(to: CGPoint(x: screen.x, y: screen.y))
                }
                if draftPoints.count >= 3 {
                    draftPath.closeSubpath()
                    context.fill(
                        draftPath,
                        with: .color(RobotPalette.highlight.opacity(0.18))
                    )
                }
                context.stroke(
                    draftPath,
                    with: .color(RobotPalette.highlight),
                    style: StrokeStyle(lineWidth: 2, dash: [7, 4])
                )

                for point in draftPoints {
                    let screen = transform.screenPoint(for: point)
                    let rect = CGRect(
                        x: screen.x - 5,
                        y: screen.y - 5,
                        width: 10,
                        height: 10
                    )
                    context.fill(Path(ellipseIn: rect), with: .color(RobotPalette.highlight))
                    context.stroke(Path(ellipseIn: rect), with: .color(.black), lineWidth: 1)
                }
            }

            if let draftNavigationGoal {
                let screen = transform.screenPoint(for: draftNavigationGoal)
                if let direction = transform.screenDirection(
                    at: draftNavigationGoal,
                    yaw: draftNavigationYaw
                ) {
                    let arrow = headingArrow(
                        from: CGPoint(x: screen.x, y: screen.y),
                        direction: direction,
                        startOffset: 10,
                        length: 24,
                        headLength: 9,
                        headHalfWidth: 6.5
                    )
                    context.stroke(
                        arrow.shaft,
                        with: .color(.black.opacity(0.5)),
                        style: StrokeStyle(lineWidth: 6, lineCap: .round)
                    )
                    context.stroke(
                        arrow.shaft,
                        with: .color(RobotPalette.success),
                        style: StrokeStyle(lineWidth: 3, lineCap: .round)
                    )
                    context.fill(arrow.head, with: .color(RobotPalette.success))
                    context.stroke(arrow.head, with: .color(.white), lineWidth: 1.5)
                }
                let outer = CGRect(
                    x: screen.x - 10,
                    y: screen.y - 10,
                    width: 20,
                    height: 20
                )
                context.fill(
                    Path(ellipseIn: outer),
                    with: .color(RobotPalette.success.opacity(0.9))
                )
                context.stroke(Path(ellipseIn: outer), with: .color(.white), lineWidth: 2)
            }

            // Amadeus zuletzt, über Räumen und Entwürfen. Mittelpunkt und
            // Richtung über dieselbe Transformation; Größe fest in Punkten.
            if case let .visible(pose, confirmation) = robotMarker {
                let screen = transform.screenPoint(for: pose.position)
                let center = CGPoint(x: screen.x, y: screen.y)
                let color = Self.markerColor(for: confirmation)
                if let direction = transform.screenDirection(at: pose.position, yaw: pose.yaw) {
                    let arrow = headingArrow(
                        from: center,
                        direction: direction,
                        startOffset: 8,
                        length: 22,
                        headLength: 9,
                        headHalfWidth: 6.5
                    )
                    context.stroke(
                        arrow.shaft,
                        with: .color(.black.opacity(0.55)),
                        style: StrokeStyle(lineWidth: 7, lineCap: .round)
                    )
                    context.stroke(
                        arrow.shaft,
                        with: .color(color),
                        style: StrokeStyle(lineWidth: 3.5, lineCap: .round)
                    )
                    context.fill(arrow.head, with: .color(color))
                    context.stroke(arrow.head, with: .color(.white), lineWidth: 1.5)
                }
                let radius: CGFloat = 9
                let dot = CGRect(
                    x: center.x - radius,
                    y: center.y - radius,
                    width: radius * 2,
                    height: radius * 2
                )
                context.fill(
                    Path(ellipseIn: dot.insetBy(dx: -3, dy: -3)),
                    with: .color(.black.opacity(0.35))
                )
                context.fill(Path(ellipseIn: dot), with: .color(color))
                context.stroke(Path(ellipseIn: dot), with: .color(.white), lineWidth: 2.5)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .allowsHitTesting(false)
    }

    /// Pfeil mit fester Bildschirmgröße (unabhängig vom Zoom) ab `center` in
    /// Richtung `direction` (Einheitsvektor auf dem Bildschirm).
    private func headingArrow(
        from center: CGPoint,
        direction: ViewportPoint,
        startOffset: CGFloat,
        length: CGFloat,
        headLength: CGFloat,
        headHalfWidth: CGFloat
    ) -> (shaft: Path, head: Path) {
        let dx = CGFloat(direction.x)
        let dy = CGFloat(direction.y)
        let start = CGPoint(x: center.x + dx * startOffset, y: center.y + dy * startOffset)
        let base = CGPoint(x: center.x + dx * length, y: center.y + dy * length)
        let tip = CGPoint(
            x: center.x + dx * (length + headLength),
            y: center.y + dy * (length + headLength)
        )
        var shaft = Path()
        shaft.move(to: start)
        shaft.addLine(to: base)
        var head = Path()
        head.move(to: tip)
        head.addLine(to: CGPoint(x: base.x - dy * headHalfWidth, y: base.y + dx * headHalfWidth))
        head.addLine(to: CGPoint(x: base.x + dy * headHalfWidth, y: base.y - dx * headHalfWidth))
        head.closeSubpath()
        return (shaft, head)
    }

    /// Grün: Standort bestätigt; gelb: noch nicht bestätigt; blau: neutral
    /// (keine Standortbestätigung verfügbar, z. B. in der Handkartierung).
    private static func markerColor(for confirmation: RobotPoseConfirmation) -> Color {
        switch confirmation {
        case .confirmed:
            return RobotPalette.success
        case .notConfirmed:
            return RobotPalette.highlight
        case .unknown:
            return Color(hex: 0x5B9BFF)
        }
    }

    private func robotCaption(_ caption: String) -> some View {
        HStack(spacing: 6) {
            Circle()
                .fill(captionColor)
                .frame(width: 10, height: 10)
                .overlay {
                    Circle().stroke(Color.white, lineWidth: 1)
                }
            Text(caption)
                .font(.caption.weight(.semibold))
                .foregroundStyle(.white)
                .lineLimit(1)
        }
        .padding(.horizontal, 9)
        .frame(minHeight: 28)
        .background(Color.black.opacity(0.62))
        .clipShape(Capsule())
        .accessibilityElement(children: .combine)
        .accessibilityLabel(Text("Amadeus: \(caption)"))
    }

    private var captionColor: Color {
        switch robotMarker {
        case .hidden, .outsideMap:
            return RobotPalette.highlight
        case let .visible(_, confirmation):
            return Self.markerColor(for: confirmation)
        }
    }

    private func polygonPath(
        _ polygon: [MapPoint],
        transform: RobotMapViewportTransform
    ) -> Path {
        var path = Path()
        guard let first = polygon.first else { return path }
        let firstScreen = transform.screenPoint(for: first)
        path.move(to: CGPoint(x: firstScreen.x, y: firstScreen.y))
        for point in polygon.dropFirst() {
            let screen = transform.screenPoint(for: point)
            path.addLine(to: CGPoint(x: screen.x, y: screen.y))
        }
        path.closeSubpath()
        return path
    }

    private func polygonCenter(
        _ polygon: [MapPoint],
        transform: RobotMapViewportTransform
    ) -> CGPoint? {
        guard !polygon.isEmpty else { return nil }
        let sum = polygon.reduce((x: 0.0, y: 0.0)) {
            ($0.x + $1.x, $0.y + $1.y)
        }
        let center = MapPoint(
            x: sum.x / Double(polygon.count),
            y: sum.y / Double(polygon.count)
        )
        let screen = transform.screenPoint(for: center)
        return CGPoint(x: screen.x, y: screen.y)
    }

    private func viewportTransform(in size: CGSize) -> RobotMapViewportTransform? {
        guard let map, size.width > 0, size.height > 0 else { return nil }
        return RobotMapViewportTransform(
            map: map,
            viewportWidth: size.width,
            viewportHeight: size.height,
            scale: displayedScale,
            offsetX: offset.width + gestureOffset.width,
            offsetY: offset.height + gestureOffset.height,
            rotationRadians: displayedRotation.radians
        )
    }

    private func roomColor(_ value: String?) -> Color {
        guard let value,
              value.count == 7,
              let parsed = UInt32(value.dropFirst(), radix: 16) else {
            return RobotPalette.accent
        }
        return Color(hex: parsed)
    }

    private func combinedGesture(in size: CGSize) -> some Gesture {
        SimultaneousGesture(
            SimultaneousGesture(
                MagnificationGesture()
                    .updating($gestureScale) { value, state, _ in
                        state = value
                    }
                    .onEnded { value in
                        setScale(scale * value, in: size)
                    },
                DragGesture(minimumDistance: 4)
                    .updating($gestureOffset) { value, state, _ in
                        guard displayedScale > 1 else {
                            state = .zero
                            return
                        }
                        state = value.translation
                    }
                    .onEnded { value in
                        guard scale > 1 else {
                            offset = .zero
                            return
                        }
                        let proposed = CGSize(
                            width: offset.width + value.translation.width,
                            height: offset.height + value.translation.height
                        )
                        offset = clampedOffset(
                            proposed,
                            in: size,
                            scale: scale,
                            rotation: displayedRotation
                        )
                    }
            ),
            RotationGesture()
                .updating($gestureRotation) { value, state, _ in
                    state = value
                }
                .onEnded { value in
                    setRotation(
                        Angle(radians: rotation.radians + value.radians),
                        in: size
                    )
                }
        )
    }

    private func setScale(_ proposed: CGFloat, in size: CGSize) {
        let newScale = min(8, max(1, proposed))
        withAnimation(.easeOut(duration: 0.16)) {
            scale = newScale
            offset = newScale == 1
                ? .zero
                : clampedOffset(
                    offset,
                    in: size,
                    scale: newScale,
                    rotation: displayedRotation
                )
        }
    }

    private func setRotation(_ proposed: Angle, in size: CGSize) {
        let normalizedRadians = proposed.radians
            .truncatingRemainder(dividingBy: 2 * Double.pi)
        let newRotation = Angle(radians: normalizedRadians)
        withAnimation(.easeOut(duration: 0.16)) {
            rotation = newRotation
            offset = scale == 1
                ? .zero
                : clampedOffset(
                    offset,
                    in: size,
                    scale: scale,
                    rotation: newRotation
                )
        }
    }

    private func clampedOffset(
        _ proposed: CGSize,
        in size: CGSize,
        scale: CGFloat,
        rotation: Angle
    ) -> CGSize {
        let fittedSize = fittedImageSize(in: size)
        let cosine = abs(CGFloat(cos(rotation.radians)))
        let sine = abs(CGFloat(sin(rotation.radians)))
        let rotatedWidth = (cosine * fittedSize.width + sine * fittedSize.height) * scale
        let rotatedHeight = (sine * fittedSize.width + cosine * fittedSize.height) * scale
        let maximumX = max(0, (rotatedWidth - size.width) / 2)
        let maximumY = max(0, (rotatedHeight - size.height) / 2)
        return CGSize(
            width: min(maximumX, max(-maximumX, proposed.width)),
            height: min(maximumY, max(-maximumY, proposed.height))
        )
    }

    private func fittedImageSize(in container: CGSize) -> CGSize {
        guard
            let image,
            image.width > 0,
            image.height > 0,
            container.width > 0,
            container.height > 0
        else {
            return container
        }

        let imageAspect = CGFloat(image.width) / CGFloat(image.height)
        let containerAspect = container.width / container.height
        if imageAspect > containerAspect {
            return CGSize(
                width: container.width,
                height: container.width / imageAspect
            )
        }
        return CGSize(
            width: container.height * imageAspect,
            height: container.height
        )
    }


}

#Preview {
    RobotMapView()
        .environmentObject(RobotController())
}
