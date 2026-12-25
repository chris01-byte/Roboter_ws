import SwiftUI
import UIKit

/// Karte „Auftrag in Worten“ im Reiter „Karte“, direkt unter der Karte mit
/// ihrer Leiste. Christopher gibt den Auftrag ein, die KI schlägt je einen
/// Raum vor, und erst „Fahren“ sendet denselben Raumauftrag wie „Hinfahren“.
/// Die Fahrt selbst zeigt wie immer die Kartenleiste.
struct TextOrderCard: View {
    /// Warum die Karte ins Bild soll.
    enum Attention {
        /// Ein Vorschlag wartet.
        case proposal
        case question
        /// Die Tastatur steht, es wird getippt: Der Knopf unter dem Textfeld
        /// läge sonst hinter Tastatur und NOT-AUS.
        case typing
    }

    @ObservedObject var order: TextOrderController
    @ObservedObject var mapController: RobotMapController
    @ObservedObject var draft: TextOrderDraft
    /// In einem Textfeld der Karte wird getippt.
    @Binding var isTyping: Bool
    /// Öffnet die Einstellung des KI-Rechners.
    let openSettings: () -> Void
    let needsAttention: (Attention) -> Void

    var body: some View {
        TextOrderCardView(
            content: content,
            serviceState: order.serviceState,
            proposalIsReadable: order.proposalIsReadable,
            draft: $draft.order,
            answer: $draft.answer,
            actions: TextOrderCardView.Actions(
                openSettings: openSettings,
                typing: { isTyping = $0 },
                keyboardIsUp: { needsAttention(.typing) },
                submit: { order.submit(draft.order) },
                confirm: {
                    UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                    order.confirm()
                },
                decline: { order.decline() },
                answer: { order.answer(draft.answer) },
                end: {
                    UINotificationFeedbackGenerator().notificationOccurred(.warning)
                    order.endOrder()
                }
            )
        )
        .task(id: order.serviceWatchID) {
            await order.watchService()
        }
        .onDisappear {
            isTyping = false
        }
        .onChange(of: order.flow.phase) { phase in
            switch phase {
            case let .proposal(proposal):
                guard proposal.problem == nil else {
                    // „Fahren“ hat nichts gesendet; der Grund steht da.
                    UINotificationFeedbackGenerator().notificationOccurred(.warning)
                    return
                }
                UINotificationFeedbackGenerator().notificationOccurred(.success)
                needsAttention(.proposal)
            case .question:
                draft.answer = ""
                UINotificationFeedbackGenerator().notificationOccurred(.success)
                needsAttention(.question)
            case .ended(.finished):
                // Erledigt: Platz für den nächsten Auftrag. Bei jedem anderen
                // Ende bleibt der Text zum Ändern und Wiederholen stehen.
                draft.order = ""
            case .idle, .asking, .driveRequested, .driving, .ended:
                break
            }
        }
    }

    private var content: TextOrderCardContent {
        var roomBlockingReason: String?
        if case let .proposal(proposal) = order.flow.phase {
            roomBlockingReason = mapController.textOrderBlockingReason(roomID: proposal.roomID)
        }
        return TextOrderCardContent(
            flow: order.flow,
            situation: mapController.textOrderSituation,
            roomBlockingReason: roomBlockingReason
        )
    }
}

/// Angefangener Text. Er liegt beim Reiter und nicht in der Karte: Die
/// verschwindet, wenn die Verbindung kurz abreißt, und nähme ihn sonst mit.
@MainActor
final class TextOrderDraft: ObservableObject {
    @Published var order = ""
    @Published var answer = ""
}

/// Zeichnet `TextOrderCardContent`. Kennt keinen Controller, damit sich jede
/// Phase einzeln ansehen lässt.
struct TextOrderCardView: View {
    struct Actions {
        var openSettings: () -> Void = {}
        var typing: (Bool) -> Void = { _ in }
        var keyboardIsUp: () -> Void = {}
        var submit: () -> Void = {}
        var confirm: () -> Void = {}
        var decline: () -> Void = {}
        var answer: () -> Void = {}
        var end: () -> Void = {}
    }

    let content: TextOrderCardContent
    let serviceState: TextOrderServiceState
    let proposalIsReadable: Bool
    @Binding var draft: String
    @Binding var answer: String
    var actions = Actions()

    @FocusState private var fieldIsFocused: Bool

    var body: some View {
        RobotCard {
            VStack(alignment: .leading, spacing: 11) {
                header
                if let endedAt = content.endedAt {
                    Text("Letzter Auftrag, beendet um \(endedAt.formatted(date: .omitted, time: .shortened))")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.muted)
                }
                if let text = content.orderText {
                    Text("„\(text)“")
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(RobotPalette.text)
                        .fixedSize(horizontal: false, vertical: true)
                }
                log
                ending
                stage
                endButton
                Label(TextOrderCardContent.footnote, systemImage: "checkmark.shield")
                    .font(.caption)
                    .foregroundStyle(RobotPalette.muted)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .contain)
        .onChange(of: fieldIsFocused) { isFocused in
            actions.typing(isFocused)
        }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardDidShowNotification)) { _ in
            if fieldIsFocused {
                actions.keyboardIsUp()
            }
        }
    }

    private var header: some View {
        HStack(spacing: 8) {
            Label("Auftrag in Worten", systemImage: "text.bubble.fill")
                .font(.subheadline.weight(.semibold))
                .lineLimit(1)
                .minimumScaleFactor(0.8)
            Spacer(minLength: 0)
            StatusPill(text: serviceState.label, tone: serviceState.tone.pill)
            Button(action: actions.openSettings) {
                Image(systemName: "gearshape.fill")
                    .foregroundStyle(RobotPalette.muted)
                    .frame(width: 32, height: 32)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(isActive)
            .opacity(isActive ? 0.35 : 1)
            .accessibilityLabel("KI-Rechner einstellen")
        }
    }

    private var isActive: Bool {
        if case .input = content.stage { return false }
        return true
    }

    @ViewBuilder
    private var log: some View {
        if !content.log.isEmpty {
            VStack(alignment: .leading, spacing: 5) {
                ForEach(content.log) { line in
                    HStack(alignment: .firstTextBaseline, spacing: 7) {
                        Text("\(line.id)")
                            .font(.caption.monospacedDigit())
                            .foregroundStyle(RobotPalette.muted)
                        Text(line.text)
                            .font(.caption)
                            .foregroundStyle(line.tone.color)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
        }
    }

    @ViewBuilder
    private var ending: some View {
        if let ending = content.ending {
            HStack(alignment: .top, spacing: 8) {
                Image(systemName: ending.tone.symbol)
                    .foregroundStyle(ending.tone.color)
                VStack(alignment: .leading, spacing: 3) {
                    Text(ending.title)
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(ending.tone.color)
                    if !ending.detail.isEmpty {
                        Text(ending.detail)
                            .font(.subheadline)
                            .foregroundStyle(RobotPalette.text)
                    }
                }
                .fixedSize(horizontal: false, vertical: true)
            }
            .accessibilityElement(children: .combine)
        }
    }

    @ViewBuilder
    private var stage: some View {
        switch content.stage {
        case let .input(blockedReason):
            input(blockedReason: blockedReason)
        case let .asking(since):
            HStack(spacing: 8) {
                ProgressView()
                    .tint(RobotPalette.accent)
                TimelineView(.periodic(from: since, by: 1)) { context in
                    let seconds = max(0, Int(context.date.timeIntervalSince(since)))
                    Text(seconds < 2 ? "Die KI überlegt …" : "Die KI überlegt … \(seconds) s")
                        .font(.subheadline.monospacedDigit())
                        .foregroundStyle(RobotPalette.text)
                }
            }
        case let .proposal(proposal):
            self.proposal(proposal)
        case let .question(text):
            question(text)
        case let .driveRequested(text):
            HStack(alignment: .top, spacing: 8) {
                ProgressView()
                    .tint(RobotPalette.accent)
                Text(text)
                    .font(.subheadline)
                    .foregroundStyle(RobotPalette.text)
                    .fixedSize(horizontal: false, vertical: true)
            }
        case let .driving(text):
            Label(text, systemImage: "location.fill")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(RobotPalette.text)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    // MARK: Eingabe

    @ViewBuilder
    private func input(blockedReason: String?) -> some View {
        let state = TextOrderPolicy.draftState(draft)
        field("z. B. Fahr erst ins Bad, dann in die Küche", text: $draft, send: actions.submit)
            .accessibilityIdentifier("auftrag-text")
        if state == .tooLong {
            tooLongNote
        }
        PrimaryActionButton(
            title: "KI fragen",
            systemImage: "sparkles",
            enabled: blockedReason == nil && state == .ready
        ) {
            send(actions.submit)
        }
        if let blockedReason {
            Label(blockedReason, systemImage: "lock.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.muted)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    @ViewBuilder
    private func question(_ text: String) -> some View {
        let state = TextOrderPolicy.draftState(answer)
        Label(text, systemImage: "questionmark.bubble.fill")
            .font(.headline)
            .foregroundStyle(RobotPalette.text)
            .fixedSize(horizontal: false, vertical: true)
        field("Deine Antwort", text: $answer, send: actions.answer)
            .accessibilityIdentifier("auftrag-antwort")
        if state == .tooLong {
            tooLongNote
        }
        PrimaryActionButton(title: "Antworten", systemImage: "arrow.up", enabled: state == .ready) {
            send(actions.answer)
        }
    }

    private var tooLongNote: some View {
        Text("Zu lang: höchstens \(TextOrderLimits.maximumOrderLength) Zeichen.")
            .font(.caption)
            .foregroundStyle(RobotPalette.highlight)
    }

    /// Mehrzeilig, damit ein diktierter Auftrag vor dem Senden ganz zu lesen
    /// ist. „Senden“ auf der Tastatur wirkt wie der Knopf darunter; gefragt
    /// wird damit nur die KI, gefahren wird dadurch nie.
    private func field(_ prompt: String, text: Binding<String>, send action: @escaping () -> Void) -> some View {
        TextField(prompt, text: text, axis: .vertical)
            .lineLimit(1...5)
            .submitLabel(.send)
            .focused($fieldIsFocused)
            .onChange(of: text.wrappedValue) { [old = text.wrappedValue] new in
                guard let typed = TextOrderPolicy.textWithoutReturn(old: old, new: new) else { return }
                text.wrappedValue = typed
                send(action)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 11)
            .frame(minHeight: 48)
            .background(RobotPalette.surfaceRaised)
            .overlay {
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .stroke(RobotPalette.line, lineWidth: 1)
            }
            .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
    }

    private func send(_ action: () -> Void) {
        fieldIsFocused = false
        action()
    }

    // MARK: Vorschlag

    @ViewBuilder
    private func proposal(_ proposal: TextOrderCardContent.Proposal) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Label(proposal.title, systemImage: "sparkles")
                .font(.headline)
                .foregroundStyle(RobotPalette.highlight)
            if !proposal.reason.isEmpty {
                Text(proposal.reason)
                    .font(.subheadline)
                    .foregroundStyle(RobotPalette.text)
            }
        }
        .fixedSize(horizontal: false, vertical: true)

        if let blockedReason = proposal.blockedReason {
            Label(blockedReason, systemImage: "lock.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.highlight)
                .fixedSize(horizontal: false, vertical: true)
        } else if let problem = proposal.problem {
            Label(problem, systemImage: "xmark.octagon.fill")
                .font(.caption)
                .foregroundStyle(RobotPalette.danger)
                .fixedSize(horizontal: false, vertical: true)
        }

        HStack(spacing: 10) {
            Button(action: actions.decline) {
                Text("Nein")
                    .font(.body.weight(.bold))
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .foregroundStyle(RobotPalette.text)
                    .background(RobotPalette.surfaceRaised)
                    .overlay {
                        RoundedRectangle(cornerRadius: 10, style: .continuous)
                            .stroke(RobotPalette.line, lineWidth: 1)
                    }
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
            }
            .buttonStyle(.plain)
            .accessibilityHint("Beendet den Auftrag.")

            PrimaryActionButton(
                title: "Fahren",
                systemImage: "location.fill",
                enabled: proposalIsReadable && proposal.blockedReason == nil,
                action: actions.confirm
            )
            .accessibilityLabel("Zu \(proposal.roomName) fahren")
            .accessibilityIdentifier("auftrag-fahren")
        }
        Text(TextOrderCardContent.proposalNote)
            .font(.caption)
            .foregroundStyle(RobotPalette.muted)
            .fixedSize(horizontal: false, vertical: true)
    }

    // MARK: Ende

    @ViewBuilder
    private var endButton: some View {
        if let button = content.endButton {
            Button(action: actions.end) {
                Label(button.title, systemImage: "xmark.circle.fill")
                    .font(.subheadline.weight(.semibold))
                    .frame(maxWidth: .infinity, minHeight: 36)
            }
            .buttonStyle(.bordered)
            .tint(RobotPalette.danger)
            .disabled(!button.isEnabled)
        }
    }
}

/// Was der Reiter „Karte“ rund um den Auftrag in Worten braucht: die
/// Einstellung als eigenes Blatt, und der Bildschirm bleibt an, solange ein
/// Auftrag läuft. Sperrte sich das iPhone während einer Fahrt, wäre die App im
/// Hintergrund und der Auftrag zu Ende.
struct TextOrderTabSupport: ViewModifier {
    @ObservedObject var order: TextOrderController
    @Binding var showsSettings: Bool

    func body(content: Content) -> some View {
        content
            .sheet(isPresented: $showsSettings) {
                TextOrderSettingsSheet(order: order)
            }
            .onChange(of: order.flow.isActive) { isActive in
                UIApplication.shared.isIdleTimerDisabled = isActive
            }
            .onDisappear {
                UIApplication.shared.isIdleTimerDisabled = false
            }
    }
}

/// Zeile am Ende des Reiters: Ist ein KI-Rechner eingerichtet? Ohne ihn
/// verhält sich die App wie vor diesem Ausbau.
struct TextOrderServiceRow: View {
    @ObservedObject var order: TextOrderController
    let openSettings: () -> Void

    var body: some View {
        RobotCard {
            Button(action: openSettings) {
                HStack(spacing: 11) {
                    Image(systemName: "text.bubble.fill")
                        .foregroundStyle(RobotPalette.accent)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Auftrag in Worten")
                            .font(.subheadline.weight(.semibold))
                            .foregroundStyle(RobotPalette.text)
                        Text(caption)
                            .font(.caption)
                            .foregroundStyle(RobotPalette.muted)
                            .multilineTextAlignment(.leading)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    Spacer(minLength: 0)
                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundStyle(RobotPalette.muted)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(order.flow.isActive)
            .accessibilityIdentifier("auftrag-einrichten")
        }
    }

    private var caption: String {
        guard let endpoint = order.endpoint else {
            return "KI-Rechner einrichten. Ohne ihn fährt Amadeus nur über „Hinfahren“."
        }
        return "KI-Rechner: \(TextOrderServiceAddress.short(endpoint.address)). "
            + "Die Karte erscheint in der Raumfahrt."
    }
}

/// Adresse und Kopplungscode des Auftragsdienstes.
struct TextOrderSettingsSheet: View {
    @ObservedObject var order: TextOrderController
    @Environment(\.dismiss) private var dismiss

    @State private var address = ""
    @State private var pairingCode = ""
    /// Warum nicht gespeichert wurde.
    @State private var problem: String?
    /// Nach „Speichern und prüfen“: Das Ergebnis der Prüfung zeigen.
    @State private var wasSaved = false
    @State private var asksForRemoval = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("192.168.178.40", text: $address)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .accessibilityLabel("Adresse")
                } header: {
                    Text("Adresse des KI-Rechners")
                } footer: {
                    Text("Der Auftragsdienst zeigt beim Start Adresse und Kopplungscode an.")
                }
                Section {
                    TextField("ABCD-EFGH-JKMN", text: $pairingCode)
                        .font(.body.monospaced())
                        .textInputAutocapitalization(.characters)
                        .autocorrectionDisabled()
                        .accessibilityLabel("Kopplungscode")
                } header: {
                    Text("Kopplungscode")
                }
                Section {
                    Button("Speichern und prüfen", action: save)
                        .disabled(address.isEmpty || pairingCode.isEmpty)
                    if let problem {
                        Label(problem, systemImage: "exclamationmark.triangle.fill")
                            .font(.subheadline)
                            .foregroundStyle(RobotPalette.danger)
                    } else if wasSaved {
                        checkResult
                    }
                } footer: {
                    Text(
                        "An den KI-Rechner geht nur Text: dein Auftrag und deine Antworten, Name und "
                            + "Kennung der Räume mit Fahrziel, der Raum, in dem Amadeus steht, und die "
                            + "Meldungen zu den Fahrten. Keine Karte, keine Bilder."
                    )
                }
                if order.endpoint != nil {
                    Section {
                        Button("KI-Rechner entfernen", role: .destructive) {
                            asksForRemoval = true
                        }
                    }
                }
            }
            .navigationTitle("Auftrag in Worten")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Schließen") { dismiss() }
                }
            }
            .confirmationDialog(
                "KI-Rechner entfernen?",
                isPresented: $asksForRemoval,
                titleVisibility: .visible
            ) {
                Button("Entfernen", role: .destructive, action: remove)
                Button("Abbrechen", role: .cancel) {}
            } message: {
                Text("Adresse und Kopplungscode werden gelöscht. „Hinfahren“ geht wie immer.")
            }
        }
        .preferredColorScheme(.dark)
        .tint(RobotPalette.accent)
        .onAppear {
            guard let endpoint = order.endpoint else { return }
            address = TextOrderServiceAddress.short(endpoint.address)
            pairingCode = endpoint.pairingCode
        }
    }

    @ViewBuilder
    private var checkResult: some View {
        switch order.serviceState {
        case .notConfigured, .unknown, .checking:
            HStack(spacing: 8) {
                ProgressView()
                Text("Gespeichert. Der KI-Rechner wird gefragt …")
                    .font(.subheadline)
            }
        case let .ready(modelName):
            Label(
                modelName.isEmpty ? "KI bereit" : "KI bereit (\(modelName))",
                systemImage: "checkmark.circle.fill"
            )
            .font(.subheadline)
            .foregroundStyle(RobotPalette.success)
        case let .problem(problem):
            Label("\(problem.label). \(problem.message)", systemImage: "xmark.octagon.fill")
                .font(.subheadline)
                .foregroundStyle(RobotPalette.danger)
        }
    }

    private func save() {
        problem = order.saveService(address: address, pairingCode: pairingCode)
        wasSaved = problem == nil
        guard wasSaved else { return }
        Task { await order.checkService() }
    }

    private func remove() {
        problem = order.removeService()
        guard problem == nil else { return }
        dismiss()
    }
}

// MARK: - Farben

extension TextOrderCardContent.Tone {
    var color: Color {
        switch self {
        case .neutral:
            return RobotPalette.text
        case .success:
            return RobotPalette.success
        case .warning:
            return RobotPalette.highlight
        case .danger:
            return RobotPalette.danger
        }
    }

    var symbol: String {
        switch self {
        case .neutral:
            return "flag.checkered"
        case .success:
            return "checkmark.circle.fill"
        case .warning:
            return "exclamationmark.circle.fill"
        case .danger:
            return "exclamationmark.triangle.fill"
        }
    }

    var pill: StatusPill.Tone {
        switch self {
        case .neutral:
            return .neutral
        case .success:
            return .success
        case .warning:
            return .warning
        case .danger:
            return .error
        }
    }
}
