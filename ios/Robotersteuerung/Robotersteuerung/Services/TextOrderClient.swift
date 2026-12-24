import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// HTTP zum Auftragsdienst auf dem KI-Rechner. Jede Frage geht genau einmal
/// hinaus; wiederholt wird nichts. Der Dienst hat keine Verbindung zu
/// Amadeus, und dieser Client auch nicht.
struct TextOrderClient: Sendable {
    struct Response: Equatable, Sendable {
        let status: Int
        let body: Data
    }

    /// Für den Zustand: Ist der KI-Rechner aus, soll das nach wenigen
    /// Sekunden feststehen. Ein Name mit „.local“ muss in der Zeit erst
    /// gefunden werden.
    static let statusTimeout: TimeInterval = 8
    /// Für eine Entscheidung. Der Dienst wartet höchstens 20 s auf eine
    /// frühere Frage und fragt das Modell dann höchstens zweimal mit je 30 s
    /// (`--zeitgrenze`); danach kommt keine Antwort mehr.
    static let decisionTimeout: TimeInterval = 90
    /// Antworten des Dienstes sind wenige hundert Bytes groß.
    static let maximumResponseBytes = 64 * 1_024

    /// Prüfnaht: eine Anfrage senden. Nur Tests ersetzen sie.
    var send: @Sendable (URLRequest) async throws -> Response = { request in
        try await TextOrderHTTP.send(request)
    }

    /// `GET /v1/zustand`
    func status(of endpoint: TextOrderEndpoint) async
        -> Result<TextOrderServiceStatus, TextOrderServiceProblem> {
        await perform(timeoutMeans: .unreachable) {
            let request = try makeRequest(
                "GET", TextOrderProtocol.statusPath, endpoint, timeout: Self.statusTimeout
            )
            return try TextOrderProtocol.serviceStatus(from: try await body(of: request))
        }
    }

    /// Fragt nach dem nächsten Schritt. Vorher kurz der Zustand: So steht in
    /// Sekunden fest, wenn der KI-Rechner aus ist, der Code nicht stimmt oder
    /// das Modell fehlt, und nicht erst nach der langen Zeitgrenze.
    func decide(_ request: TextOrderRequest, at endpoint: TextOrderEndpoint) async
        -> Result<TextOrderDecision, TextOrderServiceProblem> {
        switch await status(of: endpoint) {
        case let .failure(problem):
            return .failure(problem)
        case let .success(status):
            guard status.isReady else {
                return .failure(.modelNotReady(status.modelName))
            }
        }
        // Der Dienst hat sich eben noch gemeldet: Läuft jetzt die Zeit ab, ist
        // er zu langsam, nicht unerreichbar.
        return await perform(timeoutMeans: .timedOut) {
            var call = try makeRequest(
                "POST", TextOrderProtocol.decisionPath, endpoint, timeout: Self.decisionTimeout
            )
            call.setValue("application/json; charset=utf-8", forHTTPHeaderField: "Content-Type")
            call.httpBody = try TextOrderProtocol.requestBody(for: request)
            return try TextOrderProtocol.decision(from: try await body(of: call))
        }
    }

    private func makeRequest(
        _ method: String,
        _ path: String,
        _ endpoint: TextOrderEndpoint,
        timeout: TimeInterval
    ) throws -> URLRequest {
        guard let url = URL(string: endpoint.address + path) else {
            throw TextOrderServiceProblem.notConfigured
        }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: timeout)
        request.httpMethod = method
        request.setValue(endpoint.pairingCode, forHTTPHeaderField: TextOrderProtocol.pairingCodeHeader)
        return request
    }

    private func body(of request: URLRequest) async throws -> Data {
        // Ist der Auftrag schon beendet, geht nichts mehr hinaus.
        try Task.checkCancellation()
        let response = try await send(request)
        guard response.body.count <= Self.maximumResponseBytes else {
            throw TextOrderServiceProblem.notTheService
        }
        guard response.status == 200 else {
            throw TextOrderProtocol.problem(status: response.status, body: response.body)
        }
        return response.body
    }

    private func perform<Value: Sendable>(
        timeoutMeans timeoutProblem: TextOrderServiceProblem,
        _ work: () async throws -> Value
    ) async -> Result<Value, TextOrderServiceProblem> {
        do {
            return .success(try await work())
        } catch let problem as TextOrderServiceProblem {
            return .failure(problem)
        } catch let error as URLError
            where error.code == .appTransportSecurityRequiresSecureConnection {
            return .failure(.blockedBySystem)
        } catch let error as URLError where error.code == .timedOut {
            return .failure(timeoutProblem)
        } catch {
            return .failure(.unreachable)
        }
    }
}

/// Die eine HTTP-Sitzung der App: ohne Zwischenspeicher, ohne Cookies, nicht
/// über das Mobilfunknetz und ohne Umleitungen (der Dienst leitet nie um; so
/// geht der Kopplungscode nie an eine andere Adresse).
private enum TextOrderHTTP {
    private static let session: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        configuration.urlCache = nil
        configuration.httpCookieAcceptPolicy = .never
        configuration.httpShouldSetCookies = false
        configuration.allowsCellularAccess = false
        configuration.timeoutIntervalForResource = TextOrderClient.decisionTimeout
        return URLSession(configuration: configuration, delegate: NoRedirects(), delegateQueue: nil)
    }()

    static func send(_ request: URLRequest) async throws -> TextOrderClient.Response {
        let (body, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw TextOrderServiceProblem.notTheService
        }
        return TextOrderClient.Response(status: http.statusCode, body: body)
    }
}

private final class NoRedirects: NSObject, URLSessionTaskDelegate, Sendable {
    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        willPerformHTTPRedirection response: HTTPURLResponse,
        newRequest request: URLRequest,
        completionHandler: @escaping @Sendable (URLRequest?) -> Void
    ) {
        completionHandler(nil)
    }
}
