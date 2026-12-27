import Foundation
import Testing
@testable import Robotersteuerung

// Die App gegen den echten Auftragsdienst (Python, feste Regel statt KI) über
// HTTP auf diesem Rechner. Läuft nur mit
//
//     python3 Tools/mit_auftragsdienst.py -- swift test
//
// sonst werden die Tests übersprungen. Räume sind erfunden.

private let environment = ProcessInfo.processInfo.environment
private let serviceAddress = environment["KI_AUFTRAGSDIENST_ADRESSE"]

// Nacheinander: Der Dienst beantwortet nur eine Frage zur Zeit und meldet
// sonst „beschäftigt“.
@Suite(
    .serialized,
    .enabled(if: serviceAddress != nil, "Auftragsdienst läuft nicht (Tools/mit_auftragsdienst.py)")
)
struct TextOrderServiceTests {
    private let client = TextOrderClient()
    private let endpoint = TextOrderEndpoint(
        address: serviceAddress ?? "",
        pairingCode: environment["KI_AUFTRAGSDIENST_CODE"] ?? ""
    )

    @Test
    func theServiceIsReady() async throws {
        #expect(await client.status(of: endpoint) == .success(TextOrderServiceStatus(
            isReady: true, modelName: "regel"
        )))
        // So sieht die Einstellung in der App aus.
        #expect(TextOrderServiceAddress.normalized(endpoint.address) == .success(endpoint.address))
        #expect(TextOrderPairingCode.normalized(endpoint.pairingCode) == endpoint.pairingCode)
    }

    @Test
    func aWholeOrderWithTwoRooms() async throws {
        var run = OrderRun()
        run.orderID = UUID().uuidString
        _ = run.start("Fahr erst ins Bad, dann in die Küche")
        for (roomID, reason) in [("bad", "danach: Küche"), ("kueche", "im Auftrag genannt")] {
            let request = try #require(run.request)
            run.receive(await client.decide(request, at: endpoint))
            #expect(run.proposal?.roomID == roomID)
            #expect(run.proposal?.reason == reason)
            #expect(run.confirm() == .drive(roomID: roomID))
            run.situation.location = TextOrderLocation(roomID: roomID, isConfirmed: true)
            guard case .ask? = run.driveEnds(.arrived, "Raumziel erreicht.") else {
                Issue.record("Nächste Frage erwartet, war \(run.flow.phase)")
                return
            }
        }
        run.receive(await client.decide(try #require(run.request), at: endpoint))
        #expect(run.flow.phase == .ended(.finished("Alle genannten Räume sind erreicht.")))
    }

    @Test
    func aQuestionAndAnImpossibleOrder() async throws {
        var run = OrderRun()
        _ = run.start("Fahr mal los")
        run.receive(await client.decide(try #require(run.request), at: endpoint))
        #expect(run.flow.phase == .question("In welchen Raum soll Amadeus fahren?"))
        _ = run.answer("Küche")
        run.receive(await client.decide(try #require(run.request), at: endpoint))
        #expect(run.proposal?.roomID == "kueche")

        run = OrderRun()
        _ = run.start("Hol mir die Tasse aus der Küche")
        run.receive(await client.decide(try #require(run.request), at: endpoint))
        #expect(run.flow.phase == .ended(.impossible("Das kann Amadeus noch nicht.")))
    }

    @Test
    func aWrongCodeAndASilentAddressAreToldApart() async throws {
        let wrongCode = TextOrderEndpoint(address: endpoint.address, pairingCode: "AAAA-AAAA-AAAA")
        #expect(await client.status(of: wrongCode) == .failure(.wrongCode))
        // Port 9 („discard“) hört auf diesem Rechner niemand.
        let silent = TextOrderEndpoint(address: "http://127.0.0.1:9", pairingCode: endpoint.pairingCode)
        let started = Date()
        #expect(await client.status(of: silent) == .failure(.unreachable))
        #expect(Date().timeIntervalSince(started) < TextOrderClient.statusTimeout + 1)
    }

    /// Eine Umleitung führte Auftrag und Kopplungscode an eine Adresse, die
    /// niemand eingetragen hat. Folgte die App ihr, wäre der Dienst dahinter
    /// „bereit“.
    @Test
    func redirectsAreNotFollowed() async throws {
        let redirecting = TextOrderEndpoint(
            address: try #require(environment["KI_UMLEITUNG_ADRESSE"]),
            pairingCode: endpoint.pairingCode
        )
        #expect(await client.status(of: redirecting) == .failure(.notTheService))
    }
}
