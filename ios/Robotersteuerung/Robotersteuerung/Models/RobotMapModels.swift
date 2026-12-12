import CryptoKit
import Foundation

enum SemanticMapLimits {
    static let maximumRooms = 256
    static let maximumPolygonPointsPerRoom = 64
    static let maximumTotalPolygonPoints = 4_096
}

struct RobotMapOrigin: Sendable, Equatable, Codable {
    let positionX: Double
    let positionY: Double
    let positionZ: Double
    let orientationX: Double
    let orientationY: Double
    let orientationZ: Double
    let orientationW: Double

    var yaw: Double {
        atan2(
            2 * (orientationW * orientationZ + orientationX * orientationY),
            1 - 2 * (orientationY * orientationY + orientationZ * orientationZ)
        )
    }

    fileprivate var isValid: Bool {
        let components = [
            positionX,
            positionY,
            positionZ,
            orientationX,
            orientationY,
            orientationZ,
            orientationW
        ]
        guard components.allSatisfy(\.isFinite) else { return false }

        let quaternionLengthSquared =
            orientationX * orientationX +
            orientationY * orientationY +
            orientationZ * orientationZ +
            orientationW * orientationW
        guard quaternionLengthSquared.isFinite && quaternionLengthSquared > 1e-12 else {
            return false
        }
        return abs(sqrt(quaternionLengthSquared) - 1) <= 1e-3
    }

    private enum CodingKeys: String, CodingKey {
        case position
        case orientation
    }

    private struct Position: Codable {
        let x: Double
        let y: Double
        let z: Double
    }

    private struct Orientation: Codable {
        let x: Double
        let y: Double
        let z: Double
        let w: Double
    }

    init(
        positionX: Double,
        positionY: Double,
        positionZ: Double,
        orientationX: Double,
        orientationY: Double,
        orientationZ: Double,
        orientationW: Double
    ) {
        self.positionX = positionX
        self.positionY = positionY
        self.positionZ = positionZ
        self.orientationX = orientationX
        self.orientationY = orientationY
        self.orientationZ = orientationZ
        self.orientationW = orientationW
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        let position = try container.decode(Position.self, forKey: .position)
        let orientation = try container.decode(Orientation.self, forKey: .orientation)
        self.init(
            positionX: position.x,
            positionY: position.y,
            positionZ: position.z,
            orientationX: orientation.x,
            orientationY: orientation.y,
            orientationZ: orientation.z,
            orientationW: orientation.w
        )
        guard isValid else {
            throw DecodingError.dataCorruptedError(
                forKey: .orientation,
                in: container,
                debugDescription: "Der Kartenursprung ist nicht endlich oder enthält kein Quaternion."
            )
        }
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(
            Position(x: positionX, y: positionY, z: positionZ),
            forKey: .position
        )
        try container.encode(
            Orientation(
                x: orientationX,
                y: orientationY,
                z: orientationZ,
                w: orientationW
            ),
            forKey: .orientation
        )
    }
}

struct RobotMapSnapshot: Sendable, Equatable, Codable {
    static let maximumCellCount = 4_000_000

    let width: Int
    let height: Int
    let resolution: Double
    let origin: RobotMapOrigin
    let frameID: String
    let cells: [Int8]
    let contentFingerprint: String

    private enum CodingKeys: String, CodingKey {
        case width
        case height
        case resolution
        case origin
        case frameID
        case cells
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        try self.init(
            width: try container.decode(Int.self, forKey: .width),
            height: try container.decode(Int.self, forKey: .height),
            resolution: try container.decode(Double.self, forKey: .resolution),
            origin: try container.decode(RobotMapOrigin.self, forKey: .origin),
            frameID: try container.decode(String.self, forKey: .frameID),
            cells: try container.decode([Int].self, forKey: .cells)
        )
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(width, forKey: .width)
        try container.encode(height, forKey: .height)
        try container.encode(resolution, forKey: .resolution)
        try container.encode(origin, forKey: .origin)
        try container.encode(frameID, forKey: .frameID)
        try container.encode(cells.map(Int.init), forKey: .cells)
    }

    init(
        width: Int,
        height: Int,
        resolution: Double,
        origin: RobotMapOrigin,
        frameID: String,
        cells: [Int]
    ) throws {
        guard width > 0, height > 0 else {
            throw RobotMapValidationError.invalidDimensions(width: width, height: height)
        }

        let (cellCount, overflow) = width.multipliedReportingOverflow(by: height)
        guard !overflow else {
            throw RobotMapValidationError.cellCountOverflow(width: width, height: height)
        }
        guard cellCount <= RobotMapSnapshot.maximumCellCount else {
            throw RobotMapValidationError.cellLimitExceeded(
                actual: cellCount,
                maximum: RobotMapSnapshot.maximumCellCount
            )
        }
        guard resolution.isFinite, resolution > 0 else {
            throw RobotMapValidationError.invalidResolution(resolution)
        }
        guard origin.isValid else {
            throw RobotMapValidationError.invalidOrigin
        }

        guard let cleanedFrameID = Self.validatedFrameID(frameID) else {
            throw RobotMapValidationError.invalidFrameID
        }
        guard cells.count == cellCount else {
            throw RobotMapValidationError.invalidDataLength(
                expected: cellCount,
                actual: cells.count
            )
        }

        for (index, value) in cells.enumerated() where !(-1...100).contains(value) {
            throw RobotMapValidationError.invalidOccupancyValue(index: index, value: value)
        }

        self.width = width
        self.height = height
        self.resolution = resolution
        self.origin = origin
        self.frameID = cleanedFrameID
        self.cells = cells.map { Int8($0) }
        self.contentFingerprint = Self.makeContentFingerprint(
            width: width,
            height: height,
            resolution: resolution,
            frameID: cleanedFrameID,
            origin: origin,
            cells: self.cells
        )
    }

    /// Getrimmte ROS-Frame-ID nach den Regeln des Backends (nicht leer,
    /// höchstens 128 Unicode-Zeichen, keine Steuerzeichen) oder `nil`.
    /// Gilt für die Karte und für die Position von Amadeus.
    static func validatedFrameID(_ frameID: String) -> String? {
        let cleanedFrameID = frameID.trimmingCharacters(in: .whitespacesAndNewlines)
        let frameBytes = Data(cleanedFrameID.utf8)
        guard !cleanedFrameID.isEmpty,
              cleanedFrameID.unicodeScalars.count <= 128,
              frameBytes.count <= Int(UInt16.max),
              cleanedFrameID.unicodeScalars.allSatisfy({ scalar in
                  scalar.value >= 0x20 && scalar.value != 0x7F
              }) else {
            return nil
        }
        return cleanedFrameID
    }

    /// Liefert RGBA8888-Pixel in Bildkoordinaten (erste Zeile oben).
    ///
    /// `OccupancyGrid.data` beginnt dagegen links unten. Deshalb werden die
    /// Zeilen beim Rendern vertikal gespiegelt. Unbekannte Zellen sind grau,
    /// freie weiß und vollständig belegte schwarz. Zwischenwerte werden
    /// deterministisch als Graustufen interpoliert.
    func rgbaPixels() -> [UInt8] {
        var pixels = [UInt8](repeating: 0, count: cells.count * 4)

        for imageY in 0..<height {
            let sourceY = height - 1 - imageY
            for x in 0..<width {
                let sourceIndex = sourceY * width + x
                let destinationOffset = (imageY * width + x) * 4
                let pixel = Self.rgba(for: cells[sourceIndex])

                pixels[destinationOffset] = pixel.red
                pixels[destinationOffset + 1] = pixel.green
                pixels[destinationOffset + 2] = pixel.blue
                pixels[destinationOffset + 3] = pixel.alpha
            }
        }

        return pixels
    }

    private static func rgba(for occupancy: Int8) -> (
        red: UInt8,
        green: UInt8,
        blue: UInt8,
        alpha: UInt8
    ) {
        guard occupancy >= 0 else {
            return (127, 127, 127, 255)
        }

        let value = Int(occupancy)
        let gray = UInt8(((100 - value) * 255 + 50) / 100)
        return (gray, gray, gray, 255)
    }

    /// Derselbe inhaltsbasierte SHA-256 wie `robot_map_manager.MapSnapshot`.
    /// ROS-Zeitstempel sind absichtlich nicht enthalten. Dadurch kann die App
    /// fail-closed prüfen, dass Bitmap, gespeicherte Karte und Semantik exakt
    /// dieselbe Kartenbasis verwenden.
    private static func makeContentFingerprint(
        width: Int,
        height: Int,
        resolution: Double,
        frameID: String,
        origin: RobotMapOrigin,
        cells: [Int8]
    ) -> String {
        var hasher = SHA256()

        func update<Integer: FixedWidthInteger>(_ value: Integer) {
            var bigEndian = value.bigEndian
            withUnsafeBytes(of: &bigEndian) { bytes in
                hasher.update(data: Data(bytes))
            }
        }

        func update(_ value: Double) {
            update(value.bitPattern)
        }

        update(UInt32(width))
        update(UInt32(height))
        update(resolution)

        // Der Initializer begrenzt die Bytezahl bereits, bevor diese
        // verlustfrei in das Backendformat (UInt16) konvertiert wird.
        let frameBytes = Data(frameID.utf8)
        update(UInt16(frameBytes.count))
        hasher.update(data: frameBytes)

        update(origin.positionX)
        update(origin.positionY)
        update(origin.positionZ)
        update(origin.orientationX)
        update(origin.orientationY)
        update(origin.orientationZ)
        update(origin.orientationW)

        cells.withUnsafeBytes { bytes in
            hasher.update(data: Data(bytes))
        }

        return hasher.finalize().map { String(format: "%02x", $0) }.joined()
    }
}

struct CachedRobotMapSnapshot: Codable, Equatable, Sendable {
    let map: RobotMapSnapshot
    let savedAt: Date
}

struct RobotMapSnapshotStore: Sendable {
    private let fileURL: URL

    init(fileURL: URL = Self.defaultFileURL()) {
        self.fileURL = fileURL
    }

    func load() -> CachedRobotMapSnapshot? {
        guard let data = try? Data(contentsOf: fileURL) else { return nil }
        return try? PropertyListDecoder().decode(CachedRobotMapSnapshot.self, from: data)
    }

    func save(_ snapshot: CachedRobotMapSnapshot) throws {
        try FileManager.default.createDirectory(
            at: fileURL.deletingLastPathComponent(),
            withIntermediateDirectories: true
        )
        let encoder = PropertyListEncoder()
        encoder.outputFormat = .binary
        try encoder.encode(snapshot).write(to: fileURL, options: .atomic)
    }

    private static func defaultFileURL() -> URL {
        let directory = FileManager.default.urls(
            for: .applicationSupportDirectory,
            in: .userDomainMask
        ).first ?? FileManager.default.temporaryDirectory
        return directory
            .appendingPathComponent("Robotersteuerung", isDirectory: true)
            .appendingPathComponent("last-robot-map.plist", isDirectory: false)
    }
}

struct MapPoint: Codable, Hashable, Sendable {
    let x: Double
    let y: Double

    var isFinite: Bool { x.isFinite && y.isFinite }
}

struct SemanticNavigationGoal: Codable, Equatable, Sendable {
    let x: Double
    let y: Double
    let yaw: Double

    var point: MapPoint { MapPoint(x: x, y: y) }
    var isFinite: Bool { x.isFinite && y.isFinite && yaw.isFinite }
}

struct SemanticRoom: Codable, Equatable, Identifiable, Sendable {
    let id: String
    let name: String
    let color: String?
    let polygon: [MapPoint]
    let navigationGoal: SemanticNavigationGoal?

    enum CodingKeys: String, CodingKey {
        case id
        case name
        case color
        case polygon
        case navigationGoal = "navigation_goal"
    }

    init(
        id: String,
        name: String,
        color: String?,
        polygon: [MapPoint],
        navigationGoal: SemanticNavigationGoal? = nil
    ) throws {
        let cleanID = id
        let cleanName = name.precomposedStringWithCanonicalMapping
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard Self.isValidID(cleanID) else {
            throw SemanticMapValidationError.invalidRoomID
        }
        guard !cleanName.isEmpty, cleanName.unicodeScalars.count <= 80,
              cleanName.unicodeScalars.allSatisfy({ scalar in
                  scalar.value >= 0x20 && scalar.value != 0x7F
              }) else {
            throw SemanticMapValidationError.invalidRoomName
        }
        guard polygon.count >= 3,
              polygon.count <= SemanticMapLimits.maximumPolygonPointsPerRoom,
              polygon.allSatisfy(\.isFinite) else {
            throw SemanticMapValidationError.invalidPolygon
        }
        guard SemanticGeometry.isSimplePolygon(polygon) else {
            throw SemanticMapValidationError.invalidPolygon
        }
        if let navigationGoal {
            guard navigationGoal.isFinite,
                  (-Double.pi...Double.pi).contains(navigationGoal.yaw),
                  SemanticGeometry.strictlyContains(navigationGoal.point, in: polygon) else {
                throw SemanticMapValidationError.navigationGoalOutsideRoom
            }
        }
        if let color, !SemanticRoom.isValidColor(color) {
            throw SemanticMapValidationError.invalidColor
        }

        self.id = cleanID
        self.name = cleanName
        self.color = color
        self.polygon = polygon
        self.navigationGoal = navigationGoal
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        try self.init(
            id: container.decode(String.self, forKey: .id),
            name: container.decode(String.self, forKey: .name),
            color: container.decodeIfPresent(String.self, forKey: .color),
            polygon: container.decode([MapPoint].self, forKey: .polygon),
            navigationGoal: container.decodeIfPresent(
                SemanticNavigationGoal.self,
                forKey: .navigationGoal
            )
        )
    }

    static func isValidID(_ value: String) -> Bool {
        let bytes = Array(value.utf8)
        guard value.count == bytes.count, (1...64).contains(bytes.count),
              let firstByte = bytes.first,
              (97...122).contains(firstByte) || (48...57).contains(firstByte) else {
            return false
        }
        return bytes.allSatisfy { byte in
            (97...122).contains(byte) || (48...57).contains(byte) ||
                byte == 95 || byte == 45
        }
    }

    private static func isValidColor(_ color: String) -> Bool {
        let bytes = Array(color.utf8)
        guard bytes.count == 7, bytes.first == 35 else { return false }
        return bytes.dropFirst().allSatisfy { byte in
            (48...57).contains(byte) || (65...70).contains(byte) ||
                (97...102).contains(byte)
        }
    }
}

struct SemanticMapReference: Codable, Equatable, Sendable {
    let name: String
    let version: String
    let fingerprint: String
    let frameID: String
    let width: Int
    let height: Int
    let resolution: Double
    let origin: RobotMapOrigin

    enum CodingKeys: String, CodingKey {
        case name
        case version
        case fingerprint
        case frameID = "frame_id"
        case width
        case height
        case resolution
        case origin
    }

    var isValid: Bool {
        SemanticRoom.isValidID(name) &&
            Self.isMapVersion(version) &&
            Self.isFingerprint(fingerprint) &&
            !frameID.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
            width > 0 && height > 0 && resolution.isFinite && resolution > 0 &&
            origin.isValid
    }

    func matches(_ map: RobotMapSnapshot) -> Bool {
        isValid &&
            fingerprint == map.contentFingerprint &&
            frameID == map.frameID &&
            width == map.width &&
            height == map.height &&
            approximatelyEqual(resolution, map.resolution) &&
            origin.approximatelyEquals(map.origin)
    }

    static func isFingerprint(_ value: String) -> Bool {
        let bytes = Array(value.utf8)
        return value.count == bytes.count && bytes.count == 64 &&
            bytes.allSatisfy { byte in
                (48...57).contains(byte) || (97...102).contains(byte)
            }
    }

    private static func isMapVersion(_ value: String) -> Bool {
        let bytes = Array(value.utf8)
        guard bytes.count == 35 || bytes.count == 38 else { return false }
        func allDigits(_ range: Range<Int>) -> Bool {
            range.allSatisfy { (48...57).contains(bytes[$0]) }
        }
        func allLowerHex(_ range: Range<Int>) -> Bool {
            range.allSatisfy {
                (48...57).contains(bytes[$0]) || (97...102).contains(bytes[$0])
            }
        }
        guard allDigits(0..<8), bytes[8] == 84,
              allDigits(9..<21), bytes[21] == 90, bytes[22] == 45,
              allLowerHex(23..<35) else {
            return false
        }
        return bytes.count == 35 ||
            (bytes[35] == 45 && allDigits(36..<38))
    }
}

struct SemanticMapSnapshot: Codable, Equatable, Sendable {
    let mapRef: SemanticMapReference?
    let revision: Int?
    let rooms: [SemanticRoom]
    let editable: Bool

    enum CodingKeys: String, CodingKey {
        case mapRef = "map_ref"
        case revision
        case rooms
        case editable
    }

    var isValid: Bool {
        guard rooms.count <= SemanticMapLimits.maximumRooms,
              rooms.reduce(0, { $0 + $1.polygon.count }) <=
                SemanticMapLimits.maximumTotalPolygonPoints,
              Set(rooms.map(\.id)).count == rooms.count else { return false }
        guard let mapRef, let revision else {
            return mapRef == nil && revision == nil && rooms.isEmpty && !editable
        }
        return mapRef.isValid && revision >= 0 && rooms.allSatisfy { room in
            room.polygon.allSatisfy(mapRef.contains) &&
                (room.navigationGoal.map { mapRef.contains($0.point) } ?? true)
        }
    }
}

struct SemanticMapStatusEnvelope: Decodable, Equatable, Sendable {
    let schemaVersion: Int
    let event: String
    let ok: Bool
    let requestID: String?
    let message: String
    let semanticMap: SemanticMapSnapshot?

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case event
        case ok
        case requestID = "request_id"
        case message
        case semanticMap = "semantic_map"
    }
}

struct RobotMapManagerStatusEnvelope: Decodable, Equatable, Sendable {
    let schemaVersion: Int
    let event: String
    let ok: Bool
    let requestID: String?
    let message: String
    let map: MapState
    let storage: StorageState

    enum CodingKeys: String, CodingKey {
        case schemaVersion = "schema_version"
        case event
        case ok
        case requestID = "request_id"
        case message
        case map
        case storage
    }

    struct MapState: Decodable, Equatable, Sendable {
        let snapshotAvailable: Bool
        let summary: Summary?

        enum CodingKeys: String, CodingKey {
            case snapshotAvailable = "snapshot_available"
            case summary
        }
    }

    struct Summary: Decodable, Equatable, Sendable {
        let width: Int
        let height: Int
        let resolution: Double
        let frameID: String
        let origin: RobotMapOrigin
        let fingerprint: String

        enum CodingKeys: String, CodingKey {
            case width
            case height
            case resolution
            case frameID = "frame_id"
            case origin
            case fingerprint
        }

        func matches(_ map: RobotMapSnapshot) -> Bool {
            SemanticMapReference.isFingerprint(fingerprint) &&
                fingerprint == map.contentFingerprint &&
                width == map.width && height == map.height &&
                frameID == map.frameID &&
                approximatelyEqual(resolution, map.resolution) &&
                origin.approximatelyEquals(map.origin)
        }
    }

    struct StorageState: Decodable, Equatable, Sendable {
        let lastSaved: SavedMap?

        enum CodingKeys: String, CodingKey {
            case lastSaved = "last_saved"
        }
    }

    struct SavedMap: Decodable, Equatable, Sendable {
        let name: String
        let version: String
        let width: Int
        let height: Int
        let resolution: Double
        let frameID: String
        let fingerprint: String

        enum CodingKeys: String, CodingKey {
            case name
            case version
            case width
            case height
            case resolution
            case frameID = "frame_id"
            case fingerprint
        }

        func matches(_ map: RobotMapSnapshot) -> Bool {
            SemanticMapReference.isFingerprint(fingerprint) &&
                fingerprint == map.contentFingerprint &&
                width == map.width && height == map.height &&
                frameID == map.frameID &&
                approximatelyEqual(resolution, map.resolution)
        }
    }
}

enum SemanticMutationExpectation: Equatable, Sendable {
    case upsert(roomID: String)
    case delete(roomID: String)
}

enum SemanticMutationAcknowledgement: Equatable, Sendable {
    case accepted
    case invalidBinding
    case revisionDidNotAdvance
    case expectedRoomMissing
    case deletedRoomStillPresent
}

enum BoundedRequestTimeoutResolution: Equatable, Sendable {
    case ignore
    case statusUnknownNoRetry
}

/// Reine, testbare Entscheidungen für den semantischen Kartenclient.
/// Der Controller führt nur noch Netzwerk-I/O und Zustandsveröffentlichung aus.
enum SemanticMapClientPolicy {
    static let responseTimeoutNanoseconds: UInt64 = 12_000_000_000

    static func canOfferInitialMapSave(
        mapIsLive: Bool,
        currentMap: RobotMapSnapshot?,
        managerStatus: RobotMapManagerStatusEnvelope?,
        semanticStatus: SemanticMapStatusEnvelope?,
        saveIsPending: Bool,
        previousSaveResultIsUnknown: Bool
    ) -> Bool {
        guard mapIsLive, !saveIsPending, !previousSaveResultIsUnknown,
              let currentMap, let managerStatus,
              managerStatus.ok,
              managerStatus.map.snapshotAvailable,
              managerStatus.map.summary?.matches(currentMap) == true,
              managerStatus.storage.lastSaved?.matches(currentMap) != true,
              let semanticMap = semanticStatus?.semanticMap,
              semanticMap.isValid,
              semanticMap.mapRef == nil,
              semanticMap.revision == nil,
              semanticMap.rooms.isEmpty,
              !semanticMap.editable else {
            return false
        }
        return true
    }

    static func canEditRooms(
        mapIsLive: Bool,
        currentMap: RobotMapSnapshot?,
        managerStatus: RobotMapManagerStatusEnvelope?,
        semanticStatus: SemanticMapStatusEnvelope?,
        mutationIsPending: Bool,
        reloadIsRequired: Bool
    ) -> Bool {
        guard mapIsLive, !mutationIsPending, !reloadIsRequired,
              let currentMap, let managerStatus,
              managerStatus.ok,
              managerStatus.map.snapshotAvailable,
              managerStatus.map.summary?.matches(currentMap) == true,
              let semanticMap = semanticStatus?.semanticMap,
              semanticMap.isValid, semanticMap.editable,
              semanticMap.mapRef?.matches(currentMap) == true else {
            return false
        }
        return true
    }

    static func matchedSnapshot(
        mapIsLive: Bool,
        currentMap: RobotMapSnapshot?,
        managerStatus: RobotMapManagerStatusEnvelope?,
        semanticStatus: SemanticMapStatusEnvelope?
    ) -> SemanticMapSnapshot? {
        guard mapIsLive, let currentMap, let managerStatus, managerStatus.ok,
              managerStatus.map.snapshotAvailable,
              managerStatus.map.summary?.matches(currentMap) == true,
              let semanticMap = semanticStatus?.semanticMap,
              semanticMap.isValid,
              semanticMap.mapRef?.matches(currentMap) == true else {
            return nil
        }
        return semanticMap
    }

    static func validateMutationAcknowledgement(
        _ status: SemanticMapStatusEnvelope,
        expectedRequestID: String,
        mapIsLive: Bool,
        currentMap: RobotMapSnapshot?,
        managerStatus: RobotMapManagerStatusEnvelope?,
        expectedFingerprint: String,
        baseRevision: Int,
        expectation: SemanticMutationExpectation
    ) -> SemanticMutationAcknowledgement {
        guard status.ok, status.requestID == expectedRequestID,
              mapIsLive, let currentMap, let managerStatus,
              managerStatus.ok,
              managerStatus.map.snapshotAvailable,
              managerStatus.map.summary?.matches(currentMap) == true,
              let semanticMap = status.semanticMap,
              semanticMap.isValid, semanticMap.editable,
              let mapRef = semanticMap.mapRef,
              mapRef.fingerprint == expectedFingerprint,
              mapRef.matches(currentMap) else {
            return .invalidBinding
        }
        guard let revision = semanticMap.revision,
              revision > baseRevision else {
            return .revisionDidNotAdvance
        }
        switch expectation {
        case let .upsert(roomID):
            return semanticMap.rooms.contains(where: { $0.id == roomID })
                ? .accepted : .expectedRoomMissing
        case let .delete(roomID):
            return semanticMap.rooms.contains(where: { $0.id == roomID })
                ? .deletedRoomStillPresent : .accepted
        }
    }

    static func timeoutResolution(
        pendingRequestID: String?,
        firedRequestID: String
    ) -> BoundedRequestTimeoutResolution {
        pendingRequestID == firedRequestID ? .statusUnknownNoRetry : .ignore
    }
}

enum SemanticMapValidationError: Error, LocalizedError, Sendable, Equatable {
    case invalidStatus
    case invalidRoomID
    case invalidRoomName
    case invalidColor
    case invalidPolygon
    case navigationGoalOutsideRoom
    case pointOutsideMap

    var errorDescription: String? {
        switch self {
        case .invalidStatus:
            return "Der semantische Kartenstatus ist unvollständig oder ungültig."
        case .invalidRoomID:
            return "Die Raum-ID ist ungültig."
        case .invalidRoomName:
            return "Bitte einen Raumnamen mit höchstens 80 Zeichen eingeben."
        case .invalidColor:
            return "Die Raumfarbe ist ungültig."
        case .invalidPolygon:
            return "Die Raumfläche benötigt 3 bis 64 Punkte und darf sich nicht kreuzen."
        case .navigationGoalOutsideRoom:
            return "Der Navigationspunkt muss innerhalb des Raums liegen."
        case .pointOutsideMap:
            return "Der gewählte Punkt liegt außerhalb der Karte."
        }
    }
}

enum SemanticGeometry {
    static func contains(_ point: MapPoint, in polygon: [MapPoint]) -> Bool {
        guard polygon.count >= 3, point.isFinite else { return false }
        var inside = false
        var previous = polygon[polygon.count - 1]

        for current in polygon {
            if pointLiesOnSegment(point, previous, current) {
                return true
            }
            if (current.y > point.y) != (previous.y > point.y) {
                let crossingX = (previous.x - current.x) *
                    (point.y - current.y) / (previous.y - current.y) + current.x
                if point.x < crossingX {
                    inside.toggle()
                }
            }
            previous = current
        }
        return inside
    }

    static func isSimplePolygon(_ polygon: [MapPoint]) -> Bool {
        guard polygon.count >= 3, polygon.allSatisfy(\.isFinite) else { return false }
        guard Set(polygon).count == polygon.count else { return false }
        let twiceArea = zip(polygon, polygon.dropFirst() + [polygon[0]])
            .reduce(0.0) { result, edge in
                result + edge.0.x * edge.1.y - edge.1.x * edge.0.y
            }
        // Backend-Minimum: |Polygonfläche| >= 1e-6 m².
        guard abs(twiceArea) >= 2e-6 else { return false }

        for firstIndex in polygon.indices {
            let firstNext = (firstIndex + 1) % polygon.count
            for secondIndex in polygon.indices where secondIndex > firstIndex {
                let secondNext = (secondIndex + 1) % polygon.count
                if firstIndex == secondIndex || firstNext == secondIndex ||
                    secondNext == firstIndex {
                    continue
                }
                if segmentsIntersect(
                    polygon[firstIndex], polygon[firstNext],
                    polygon[secondIndex], polygon[secondNext]
                ) {
                    return false
                }
            }
        }
        return true
    }

    static func strictlyContains(_ point: MapPoint, in polygon: [MapPoint]) -> Bool {
        guard contains(point, in: polygon) else { return false }
        var previous = polygon[polygon.count - 1]
        for current in polygon {
            if pointLiesOnSegment(point, previous, current) { return false }
            previous = current
        }
        return true
    }

    private static func pointLiesOnSegment(
        _ point: MapPoint,
        _ start: MapPoint,
        _ end: MapPoint
    ) -> Bool {
        let cross = (point.y - start.y) * (end.x - start.x) -
            (point.x - start.x) * (end.y - start.y)
        guard abs(cross) <= 1e-8 else { return false }
        let dot = (point.x - start.x) * (end.x - start.x) +
            (point.y - start.y) * (end.y - start.y)
        guard dot >= -1e-8 else { return false }
        let lengthSquared = pow(end.x - start.x, 2) + pow(end.y - start.y, 2)
        return dot <= lengthSquared + 1e-8
    }

    private static func segmentsIntersect(
        _ firstStart: MapPoint,
        _ firstEnd: MapPoint,
        _ secondStart: MapPoint,
        _ secondEnd: MapPoint
    ) -> Bool {
        func orientation(_ a: MapPoint, _ b: MapPoint, _ c: MapPoint) -> Double {
            (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
        }

        let o1 = orientation(firstStart, firstEnd, secondStart)
        let o2 = orientation(firstStart, firstEnd, secondEnd)
        let o3 = orientation(secondStart, secondEnd, firstStart)
        let o4 = orientation(secondStart, secondEnd, firstEnd)

        if o1 * o2 < 0, o3 * o4 < 0 { return true }
        if abs(o1) <= 1e-8,
           pointLiesOnSegment(secondStart, firstStart, firstEnd) { return true }
        if abs(o2) <= 1e-8,
           pointLiesOnSegment(secondEnd, firstStart, firstEnd) { return true }
        if abs(o3) <= 1e-8,
           pointLiesOnSegment(firstStart, secondStart, secondEnd) { return true }
        if abs(o4) <= 1e-8,
           pointLiesOnSegment(firstEnd, secondStart, secondEnd) { return true }
        return false
    }
}

struct ViewportPoint: Equatable, Sendable {
    let x: Double
    let y: Double
}

/// Reine, testbare Transformation zwischen SwiftUI-Bildschirm und ROS-map.
/// Enthalten sind aspect-fit, vertikale OccupancyGrid-Spiegelung, origin-yaw
/// sowie der aktuelle Zoom und Pan der Kartenansicht.
struct RobotMapViewportTransform: Equatable, Sendable {
    let map: RobotMapSnapshot
    let viewportWidth: Double
    let viewportHeight: Double
    let scale: Double
    let offsetX: Double
    let offsetY: Double
    let rotationRadians: Double

    init(
        map: RobotMapSnapshot,
        viewportWidth: Double,
        viewportHeight: Double,
        scale: Double,
        offsetX: Double,
        offsetY: Double,
        rotationRadians: Double = 0
    ) {
        self.map = map
        self.viewportWidth = viewportWidth
        self.viewportHeight = viewportHeight
        self.scale = scale
        self.offsetX = offsetX
        self.offsetY = offsetY
        self.rotationRadians = rotationRadians
    }

    private var fittedSize: (width: Double, height: Double) {
        let imageAspect = Double(map.width) / Double(map.height)
        let viewportAspect = viewportWidth / viewportHeight
        if imageAspect > viewportAspect {
            return (viewportWidth, viewportWidth / imageAspect)
        }
        return (viewportHeight * imageAspect, viewportHeight)
    }

    func screenPoint(for mapPoint: MapPoint) -> ViewportPoint {
        let dx = mapPoint.x - map.origin.positionX
        let dy = mapPoint.y - map.origin.positionY
        let mapCosine = cos(map.origin.yaw)
        let mapSine = sin(map.origin.yaw)
        let localX = mapCosine * dx + mapSine * dy
        let localY = -mapSine * dx + mapCosine * dy

        let fitted = fittedSize
        let originX = (viewportWidth - fitted.width) / 2
        let originY = (viewportHeight - fitted.height) / 2
        let unscaledX = originX + localX / (Double(map.width) * map.resolution) * fitted.width
        let unscaledY = originY +
            (1 - localY / (Double(map.height) * map.resolution)) * fitted.height
        let centerX = viewportWidth / 2
        let centerY = viewportHeight / 2
        let scaledX = (unscaledX - centerX) * scale
        let scaledY = (unscaledY - centerY) * scale
        let rotationCosine = cos(rotationRadians)
        let rotationSine = sin(rotationRadians)
        return ViewportPoint(
            x: centerX + rotationCosine * scaledX - rotationSine * scaledY + offsetX,
            y: centerY + rotationSine * scaledX + rotationCosine * scaledY + offsetY
        )
    }

    func mapPoint(forScreenPoint point: ViewportPoint) -> MapPoint? {
        guard viewportWidth > 0, viewportHeight > 0, scale >= 1,
              scale.isFinite, offsetX.isFinite, offsetY.isFinite,
              rotationRadians.isFinite else {
            return nil
        }

        let centerX = viewportWidth / 2
        let centerY = viewportHeight / 2
        let translatedX = point.x - offsetX - centerX
        let translatedY = point.y - offsetY - centerY
        let rotationCosine = cos(rotationRadians)
        let rotationSine = sin(rotationRadians)
        let unrotatedX = rotationCosine * translatedX + rotationSine * translatedY
        let unrotatedY = -rotationSine * translatedX + rotationCosine * translatedY
        let unscaledX = centerX + unrotatedX / scale
        let unscaledY = centerY + unrotatedY / scale
        let fitted = fittedSize
        let originX = (viewportWidth - fitted.width) / 2
        let originY = (viewportHeight - fitted.height) / 2
        guard unscaledX >= originX, unscaledX <= originX + fitted.width,
              unscaledY >= originY, unscaledY <= originY + fitted.height else {
            return nil
        }

        let localX = (unscaledX - originX) / fitted.width *
            Double(map.width) * map.resolution
        let localY = (1 - (unscaledY - originY) / fitted.height) *
            Double(map.height) * map.resolution
        let mapCosine = cos(map.origin.yaw)
        let mapSine = sin(map.origin.yaw)
        return MapPoint(
            x: map.origin.positionX + mapCosine * localX - mapSine * localY,
            y: map.origin.positionY + mapSine * localX + mapCosine * localY
        )
    }

    /// Bildschirmrichtung (Einheitsvektor, y nach unten) einer Blickrichtung
    /// `yaw` im map-Frame an `point`. Berechnet mit derselben
    /// `screenPoint(for:)` wie alle Overlays, also mit Kartenursprung,
    /// Spiegelung, Zoom, Verschieben und Drehen. `nil` bei ungültigen Werten.
    func screenDirection(at point: MapPoint, yaw: Double) -> ViewportPoint? {
        guard point.isFinite, yaw.isFinite else { return nil }
        let ahead = MapPoint(x: point.x + cos(yaw), y: point.y + sin(yaw))
        let start = screenPoint(for: point)
        let end = screenPoint(for: ahead)
        let dx = end.x - start.x
        let dy = end.y - start.y
        let length = (dx * dx + dy * dy).squareRoot()
        guard length.isFinite, length > 1e-9 else { return nil }
        return ViewportPoint(x: dx / length, y: dy / length)
    }
}

private extension RobotMapOrigin {
    func approximatelyEquals(_ other: RobotMapOrigin) -> Bool {
        approximatelyEqual(positionX, other.positionX) &&
            approximatelyEqual(positionY, other.positionY) &&
            approximatelyEqual(positionZ, other.positionZ) &&
            approximatelyEqual(orientationX, other.orientationX) &&
            approximatelyEqual(orientationY, other.orientationY) &&
            approximatelyEqual(orientationZ, other.orientationZ) &&
            approximatelyEqual(orientationW, other.orientationW)
    }
}

private extension SemanticMapReference {
    func contains(_ point: MapPoint) -> Bool {
        guard point.isFinite else { return false }
        let dx = point.x - origin.positionX
        let dy = point.y - origin.positionY
        let cosine = cos(origin.yaw)
        let sine = sin(origin.yaw)
        let localX = cosine * dx + sine * dy
        let localY = -sine * dx + cosine * dy
        let epsilon = max(resolution * 1e-6, 1e-9)
        return localX >= -epsilon && localY >= -epsilon &&
            localX <= Double(width) * resolution + epsilon &&
            localY <= Double(height) * resolution + epsilon
    }
}

private func approximatelyEqual(_ first: Double, _ second: Double) -> Bool {
    abs(first - second) <= max(1e-12, max(abs(first), abs(second)) * 1e-12)
}

enum RobotMapValidationError: Error, LocalizedError, Sendable, Equatable {
    case invalidDimensions(width: Int, height: Int)
    case cellCountOverflow(width: Int, height: Int)
    case cellLimitExceeded(actual: Int, maximum: Int)
    case invalidResolution(Double)
    case invalidOrigin
    case invalidFrameID
    case invalidDataLength(expected: Int, actual: Int)
    case invalidOccupancyValue(index: Int, value: Int)

    var errorDescription: String? {
        switch self {
        case let .invalidDimensions(width, height):
            return "Die Karte hat ungültige Abmessungen (\(width) × \(height))."
        case let .cellCountOverflow(width, height):
            return "Die Zellzahl der Karte \(width) × \(height) ist nicht darstellbar."
        case let .cellLimitExceeded(actual, maximum):
            return "Die Karte enthält \(actual) Zellen; erlaubt sind höchstens \(maximum)."
        case let .invalidResolution(resolution):
            return "Die Kartenauflösung \(resolution) ist ungültig."
        case .invalidOrigin:
            return "Der Kartenursprung enthält keine gültige endliche Pose."
        case .invalidFrameID:
            return "Die Karte enthält keine gültige ROS-Frame-ID."
        case let .invalidDataLength(expected, actual):
            return "Die Karte erwartet \(expected) Zellwerte, enthält aber \(actual)."
        case let .invalidOccupancyValue(index, value):
            return "Der Kartenwert \(value) an Position \(index) liegt nicht zwischen -1 und 100."
        }
    }
}

// MARK: - Kartierdienst („Wohnung kartografieren“, Handkartierung)
//
// Gegenstelle ist `tools/kartierung/kartierdienst.py` am Jetson. Er startet und
// beendet nur die Kartiersitzung bzw. „Karte ansehen“; gefahren wird allein mit
// dem DualShock. Ob mit Antrieb gestartet wird, legt der Start am Jetson fest,
// nicht die App (Feld `antrieb` wird nur angezeigt).

/// Zustand des Kartierdienstes (Feld `zustand`).
enum MappingServiceState: String, Codable, CaseIterable, Sendable {
    case ready = "bereit"
    case starting = "startet"
    case mapping = "kartiert"
    case saving = "speichert"
    case stopping = "beendet"
    case providingMap = "stellt_bereit"
    case mapProvided = "karte"
    case failed = "fehler"
}

/// Befehle an den Kartierdienst. Keiner davon ist ein Fahrbefehl.
enum MappingServiceCommand: String, Codable, CaseIterable, Sendable {
    case start = "starten"
    case finish = "fertig"
    case abort = "abbrechen"
    case closeMap = "karte_schliessen"
    case status = "status"

    /// Nur diese Werte dürfen im Feld `erlaubt` des Status stehen.
    static let offerable: Set<MappingServiceCommand> = [.start, .finish, .abort, .closeMap]

    var displayName: String {
        switch self {
        case .start:
            return "Wohnung kartografieren"
        case .finish:
            return "Fertig – Karte speichern"
        case .abort:
            return "Abbrechen"
        case .closeMap:
            return "Karte schließen"
        case .status:
            return "Status"
        }
    }
}

/// Antwort auf einen Befehl (Feld `antwort`), erkennbar an der `request_id`.
struct MappingServiceAnswer: Codable, Equatable, Sendable {
    let requestID: String?
    let ok: Bool
    let message: String

    enum CodingKeys: String, CodingKey {
        case requestID = "request_id"
        case ok
        case message
    }
}

/// Was der Kartierdienst gerade gestartet hat (Feld `laeuft`).
struct MappingServiceRun: Codable, Equatable, Sendable {
    enum Kind: String, Codable, Sendable {
        case session = "sitzung"
        case map = "karte"
    }

    let kind: Kind
    let pid: Int

    enum CodingKeys: String, CodingKey {
        case kind = "art"
        case pid
    }
}

/// Status auf `/kartierdienst/status_json` (etwa alle 2 s und bei jeder Änderung).
struct MappingServiceStatus: Codable, Equatable, Sendable {
    let version: Int
    let state: MappingServiceState
    let text: String
    let driveEnabled: Bool
    let readyToDrive: Bool
    let allowed: [MappingServiceCommand]
    let checks: [String]
    let mapVersion: String?
    let failure: String?
    let answer: MappingServiceAnswer?
    let running: MappingServiceRun?
    let time: String

    enum CodingKeys: String, CodingKey {
        case version
        case state = "zustand"
        case text
        case driveEnabled = "antrieb"
        case readyToDrive = "bereit_zum_fahren"
        case allowed = "erlaubt"
        case checks = "pruefung"
        case mapVersion = "fassung"
        case failure = "fehler"
        case answer = "antwort"
        case running = "laeuft"
        case time = "zeit"
    }

    /// Nur Fassung 1, ein Satz für den Menschen und in `erlaubt` nur
    /// Befehle, die ein Knopf auslösen darf.
    var isValid: Bool {
        version == 1 &&
            !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
            allowed.allSatisfy { MappingServiceCommand.offerable.contains($0) }
    }

    /// Bei NICHT BEREIT während Start oder Kartierung die letzte Prüfzeile,
    /// sonst `nil`.
    var notReadyCheckLine: String? {
        guard state == .starting || state == .mapping,
              !readyToDrive,
              checks.contains(where: { $0.hasPrefix("NICHT BEREIT") }),
              let last = checks.last,
              !last.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            return nil
        }
        return last
    }
}

/// Reine, testbare Regeln für den Bereich „Wohnung kartografieren“.
enum MappingServiceClientPolicy {
    /// Höchstes Alter des letzten Status, damit ein Knopf aktiv ist. Der
    /// Kartierdienst meldet sich etwa alle 2 s.
    static let statusFreshnessInterval: TimeInterval = 6

    /// Wie lange die App auf die Antwort zu einem Befehl wartet. Der
    /// Kartierdienst antwortet erst nach dem ganzen Schritt: „starten“ bis
    /// etwa 90 s (Karte schließen bis 30 s, Prüfungen und Start bis 60 s),
    /// „fertig“ bis etwa 150 s (Speichern bis 60 s, Beenden bis 30 s, Karte
    /// bereitstellen bis 60 s). Ob er lebt, zeigt unabhängig davon die
    /// Frische des Status (6 s).
    static func responseTimeoutSeconds(for command: MappingServiceCommand) -> Int {
        switch command {
        case .start:
            return 100
        case .finish:
            return 180
        case .abort, .closeMap, .status:
            return 45
        }
    }

    static func isStatusFresh(receivedAt: Date?, now: Date) -> Bool {
        guard let receivedAt else { return false }
        let age = now.timeIntervalSince(receivedAt)
        return age >= 0 && age <= statusFreshnessInterval
    }

    /// Ein Knopf ist nur aktiv, wenn der Status frisch und gültig ist, der
    /// Kartierdienst den Befehl in `erlaubt` anbietet und keine eigene
    /// Anfrage offen ist. `status` ist kein Knopf.
    static func canSend(
        _ command: MappingServiceCommand,
        status: MappingServiceStatus?,
        receivedAt: Date?,
        now: Date,
        requestIsPending: Bool
    ) -> Bool {
        guard !requestIsPending,
              MappingServiceCommand.offerable.contains(command),
              let status, status.isValid,
              isStatusFresh(receivedAt: receivedAt, now: now) else {
            return false
        }
        return status.allowed.contains(command)
    }

    /// Zustände, in denen der Kartierdienst eine Sitzung startet, führt oder
    /// beendet. Dann speichert nur „Fertig“ die Karte; „Karte für Räume
    /// speichern“ würde eine zusätzliche Fassung der wachsenden Karte anlegen.
    static let busyStates: Set<MappingServiceState> = [
        .starting, .mapping, .saving, .stopping, .providingMap,
    ]

    /// `true`, solange der zuletzt gemeldete Zustand (auch ein veralteter)
    /// eine laufende Kartierung ist.
    static func blocksManualMapSave(status: MappingServiceStatus?) -> Bool {
        guard let status else { return false }
        return busyStates.contains(status.state)
    }

    /// Die Antwort im Status, falls sie zur eigenen Anfrage gehört.
    static func answer(
        for requestID: String?,
        in status: MappingServiceStatus
    ) -> MappingServiceAnswer? {
        guard let requestID, let answer = status.answer,
              answer.requestID == requestID else {
            return nil
        }
        return answer
    }
}

// MARK: - K-6b: Amadeus auf der Karte, Fahrziele, Raumfahrt, NOT-AUS
//
// Reine, testbare Regeln für den Reiter „Karte“. Der Controller führt nur
// Netzwerk-I/O und Zustandsveröffentlichung aus; die Ansicht zeichnet nur.
// Im Raumfahrt-Betrieb (app_modus „raumfahrt“) liefert die begrenzte
// Verbindung robot_pose, /localization/ready, /safety/estop und
// /mission_manager/status_json und nimmt /safety/estop_request und
// /mission_manager/command_json an. In der Handkartierung kommt davon nur
// robot_pose an; die übrigen Abos lehnt rosbridge still ab.

/// Winkel im Bogenmaß.
enum MapAngle {
    /// Auf [-π, π] gebracht; `nil` für nicht endliche Werte. Werte im
    /// Bereich bleiben bitgenau erhalten.
    static func normalized(_ radians: Double) -> Double? {
        guard radians.isFinite else { return nil }
        if (-Double.pi...Double.pi).contains(radians) {
            return radians
        }
        let wrapped = radians.remainder(dividingBy: 2 * Double.pi)
        return min(Double.pi, max(-Double.pi, wrapped))
    }
}

enum RobotPoseValidationError: Error, Equatable, Sendable {
    case invalidPose
    case invalidFrameID
}

/// Position und Blickrichtung von Amadeus aus `/robot_map_manager/robot_pose`
/// (geometry_msgs/PoseStamped im Frame der Karte). Geprüft wie der
/// Kartenursprung: endliche Werte und ein endliches Einheitsquaternion
/// (Toleranz 1e-3); die Frame-ID nach denselben Regeln wie bei der Karte.
struct RobotPose: Equatable, Sendable {
    let position: MapPoint
    /// Blickrichtung im map-Frame, [-π, π].
    let yaw: Double
    let frameID: String

    init(
        positionX: Double,
        positionY: Double,
        positionZ: Double,
        orientationX: Double,
        orientationY: Double,
        orientationZ: Double,
        orientationW: Double,
        frameID: String
    ) throws {
        let pose = RobotMapOrigin(
            positionX: positionX,
            positionY: positionY,
            positionZ: positionZ,
            orientationX: orientationX,
            orientationY: orientationY,
            orientationZ: orientationZ,
            orientationW: orientationW
        )
        guard pose.isValid, let yaw = MapAngle.normalized(pose.yaw) else {
            throw RobotPoseValidationError.invalidPose
        }
        guard let cleanFrameID = RobotMapSnapshot.validatedFrameID(frameID) else {
            throw RobotPoseValidationError.invalidFrameID
        }
        self.position = MapPoint(x: positionX, y: positionY)
        self.yaw = yaw
        self.frameID = cleanFrameID
    }
}

/// Wie sicher der angezeigte Standort ist (aus `/localization/ready`).
enum RobotPoseConfirmation: Equatable, Sendable {
    /// Frisches `true`: Amadeus hat sich auf der Karte wiedergefunden.
    case confirmed
    /// Frisches `false`: Standort noch nicht bestätigt.
    case notConfirmed
    /// Kein frischer Wert (in der Handkartierung lehnt rosbridge das Thema ab).
    case unknown

    var caption: String {
        switch self {
        case .confirmed:
            return "Standort bestätigt"
        case .notConfirmed:
            return "Standort noch nicht bestätigt"
        case .unknown:
            return "Position"
        }
    }
}

/// Was die Karte für Amadeus zeigt.
enum RobotPoseMarkerState: Equatable, Sendable {
    /// Keine frische Position im Frame der Live-Karte: nichts zeigen.
    case hidden
    /// Frische Position außerhalb der Karte: kein Punkt, nur der Hinweis.
    case outsideMap(RobotPoseConfirmation)
    /// Punkt mit Blickrichtung.
    case visible(RobotPose, RobotPoseConfirmation)

    var caption: String? {
        switch self {
        case .hidden:
            return nil
        case .outsideMap:
            return "Position außerhalb der Karte"
        case let .visible(_, confirmation):
            return confirmation.caption
        }
    }
}

/// Fahrziel aus der Position von Amadeus („Hier, wo Amadeus steht“).
enum RobotPoseGoalDecision: Equatable, Sendable {
    /// Position verwendbar. `confirmed == false`: ohne Standortbestätigung
    /// (Thema nicht verfügbar); nur nach ausdrücklicher Warnung setzen.
    case available(x: Double, y: Double, yaw: Double, confirmed: Bool)
    case blocked(String)
}

/// Frische und Anzeige der Live-Signale auf der Kartenverbindung. Frisch
/// heißt: nach der Uhr der App vor höchstens der jeweiligen Frist empfangen.
enum RobotLiveSignalPolicy {
    /// Höchstes Alter der Position (Quelle 5 Hz, Drossel 200 ms).
    static let poseMaximumAge: TimeInterval = 1.5
    /// Höchstes Alter von `/localization/ready` (Quelle 5 Hz).
    static let localizationReadyMaximumAge: TimeInterval = 1.5
    /// Takt, in dem der Controller die Frische neu bewertet.
    static let refreshIntervalNanoseconds: UInt64 = 250_000_000

    static func isFresh(receivedAt: Date?, now: Date, maximumAge: TimeInterval) -> Bool {
        guard let receivedAt else { return false }
        let age = now.timeIntervalSince(receivedAt)
        return age >= 0 && age <= maximumAge
    }

    /// Wert von `/localization/ready`, solange er frisch ist; sonst `nil`.
    static func freshLocalizationReady(value: Bool?, receivedAt: Date?, now: Date) -> Bool? {
        guard let value,
              isFresh(receivedAt: receivedAt, now: now, maximumAge: localizationReadyMaximumAge) else {
            return nil
        }
        return value
    }

    static func confirmation(freshLocalizationReady: Bool?) -> RobotPoseConfirmation {
        switch freshLocalizationReady {
        case .some(true):
            return .confirmed
        case .some(false):
            return .notConfirmed
        case .none:
            return .unknown
        }
    }

    /// Der Frame der Position muss der Frame der angezeigten Karte sein;
    /// trägt die Karte keinen, gilt „map“.
    static func frameMatches(poseFrameID: String, mapFrameID: String) -> Bool {
        let expected = mapFrameID.trimmingCharacters(in: .whitespacesAndNewlines)
        return poseFrameID == (expected.isEmpty ? "map" : expected)
    }

    /// Punkt nur bei live empfangener Karte, frischer Position und passendem
    /// Frame; nie ein veralteter Punkt.
    static func markerState(
        pose: RobotPose?,
        poseReceivedAt: Date?,
        map: RobotMapSnapshot?,
        mapIsLive: Bool,
        localizationReady: Bool?,
        localizationReadyReceivedAt: Date?,
        now: Date
    ) -> RobotPoseMarkerState {
        guard mapIsLive, let pose, let map,
              isFresh(receivedAt: poseReceivedAt, now: now, maximumAge: poseMaximumAge),
              frameMatches(poseFrameID: pose.frameID, mapFrameID: map.frameID) else {
            return .hidden
        }
        let poseConfirmation = Self.confirmation(
            freshLocalizationReady: Self.freshLocalizationReady(
                value: localizationReady,
                receivedAt: localizationReadyReceivedAt,
                now: now
            )
        )
        guard map.contains(pose.position) else {
            return .outsideMap(poseConfirmation)
        }
        return .visible(pose, poseConfirmation)
    }

    /// „Hier, wo Amadeus steht“: nur mit sichtbarem Punkt. Ist die
    /// Standortfreigabe zu erwarten (Thema auf dieser Verbindung gesehen oder
    /// Raumfahrt-Betrieb), braucht es ein frisches `true`. Ohne das Thema
    /// (Handkartierung) ist die Position nur mit Warnung verwendbar.
    static func goalFromRobotPose(
        marker: RobotPoseMarkerState,
        localizationExpected: Bool
    ) -> RobotPoseGoalDecision {
        switch marker {
        case .hidden:
            return .blocked("Keine aktuelle Position von Amadeus.")
        case .outsideMap:
            return .blocked("Die Position von Amadeus liegt außerhalb der Karte.")
        case let .visible(pose, confirmation):
            switch confirmation {
            case .confirmed:
                return .available(
                    x: pose.position.x,
                    y: pose.position.y,
                    yaw: pose.yaw,
                    confirmed: true
                )
            case .notConfirmed:
                return .blocked(
                    "Standort noch nicht bestätigt. Warten, bis Amadeus sich wiedergefunden hat."
                )
            case .unknown:
                guard !localizationExpected else {
                    return .blocked("Keine aktuelle Standortbestätigung von Amadeus.")
                }
                return .available(
                    x: pose.position.x,
                    y: pose.position.y,
                    yaw: pose.yaw,
                    confirmed: false
                )
            }
        }
    }
}

/// Freiraum um einen Punkt der Karte.
enum NavigationGoalClearance: Equatable, Sendable {
    case free
    case occupiedCellNearby
    /// Unbekannte Zelle (-1) oder Fläche außerhalb der Karte in der Nähe.
    case unknownCellNearby
}

extension RobotMapSnapshot {
    /// Kartenpunkt (map-Frame) in Metern entlang der Kartenachsen, gemessen
    /// von der Ecke der Zelle (0, 0), dem Ursprung des OccupancyGrid.
    func gridMeters(for point: MapPoint) -> (x: Double, y: Double) {
        let dx = point.x - origin.positionX
        let dy = point.y - origin.positionY
        let cosine = cos(origin.yaw)
        let sine = sin(origin.yaw)
        return (cosine * dx + sine * dy, -sine * dx + cosine * dy)
    }

    /// Liegt der Punkt im Kartenrechteck? Gleiche Toleranz wie die
    /// Prüfung der Raumbeschriftungen gegen die Kartenreferenz.
    func contains(_ point: MapPoint) -> Bool {
        guard point.isFinite else { return false }
        let local = gridMeters(for: point)
        let epsilon = max(resolution * 1e-6, 1e-9)
        return local.x >= -epsilon && local.y >= -epsilon &&
            local.x <= Double(width) * resolution + epsilon &&
            local.y <= Double(height) * resolution + epsilon
    }

    /// Prüft jede Zelle, deren Fläche näher als `radius` am Punkt liegt.
    /// Belegt ab `occupiedThreshold`; unbekannte Zellen (-1) und Flächen
    /// außerhalb der Karte gelten nicht als frei.
    func clearance(
        around point: MapPoint,
        radius: Double,
        occupiedThreshold: Int
    ) -> NavigationGoalClearance {
        guard contains(point), radius.isFinite, radius >= 0,
              2 * radius / resolution <= 4_000 else {
            return .unknownCellNearby
        }
        let local = gridMeters(for: point)
        let firstColumn = Int(((local.x - radius) / resolution).rounded(.down))
        let lastColumn = Int(((local.x + radius) / resolution).rounded(.down))
        let firstRow = Int(((local.y - radius) / resolution).rounded(.down))
        let lastRow = Int(((local.y + radius) / resolution).rounded(.down))
        let radiusSquared = radius * radius
        var unknownNearby = false

        for row in firstRow...lastRow {
            let cellMinimumY = Double(row) * resolution
            let dy = max(cellMinimumY - local.y, 0, local.y - (cellMinimumY + resolution))
            for column in firstColumn...lastColumn {
                let cellMinimumX = Double(column) * resolution
                let dx = max(cellMinimumX - local.x, 0, local.x - (cellMinimumX + resolution))
                guard dx * dx + dy * dy < radiusSquared else { continue }
                guard column >= 0, column < width, row >= 0, row < height else {
                    unknownNearby = true
                    continue
                }
                let value = Int(cells[row * width + column])
                if value >= occupiedThreshold {
                    return .occupiedCellNearby
                }
                if value < 0 {
                    unknownNearby = true
                }
            }
        }
        return unknownNearby ? .unknownCellNearby : .free
    }
}

enum NavigationGoalProblem: Error, LocalizedError, Equatable, Sendable {
    case mapUnavailable
    case roomUnavailable
    case notFinite
    case outsideRoom
    case outsideMap
    case tooCloseToObstacle
    case tooCloseToUnknown

    var errorDescription: String? {
        switch self {
        case .mapUnavailable:
            return "Keine aktuelle Karte."
        case .roomUnavailable:
            return "Der Raum ist gerade nicht bearbeitbar."
        case .notFinite:
            return "Das Fahrziel enthält ungültige Werte."
        case .outsideRoom:
            return "Das Fahrziel muss innerhalb des Raums liegen."
        case .outsideMap:
            return "Das Fahrziel liegt außerhalb der Karte."
        case .tooCloseToObstacle:
            return "Zu nah an Wand oder Möbel (mindestens \(NavigationGoalPolicy.minimumClearanceCentimeters) cm frei)"
        case .tooCloseToUnknown:
            return "Zu nah an unbekannter Fläche (mindestens \(NavigationGoalPolicy.minimumClearanceCentimeters) cm frei)"
        }
    }
}

/// Prüfung eines Fahrziels in der App, bevor es gesendet wird. Der
/// Raumspeicher prüft danach selbst noch einmal (endlich, Blickrichtung in
/// [-π, π], in der Karte, strikt im Raum); den Freiraum prüft nur die App.
/// Dieselbe Prüfung gilt vor „Hinfahren“ für das gespeicherte Fahrziel
/// (`RoomDrivePolicy.storedGoalIssue`).
enum NavigationGoalPolicy {
    /// Freiraum, den die App um ein Fahrziel verlangt: 50 cm, Entscheidung
    /// des Projektinhabers vom 10.12.2026 („Setze die Grenze nur auf 50cm
    /// und gut ist!“; 08.–10.12.2026: 60 cm, davor 45 cm). Das Laser-
    /// Haltefeld vorn (x 0,31…0,43 m, y ±0,25 m) sperrt auch das Drehen auf
    /// der Stelle und überstreicht dabei einen Ring bis 0,50 m um die
    /// Robotermitte; Nav2 darf bis zu 0,15 m neben dem Ziel drehen. Steht
    /// dort etwas, kann das Drehen am Ziel gesperrt werden.
    static let minimumClearanceMeters = 0.50
    /// Dieselbe Grenze in ganzen Zentimetern für die Texte der App.
    static var minimumClearanceCentimeters: Int {
        Int((minimumClearanceMeters * 100).rounded())
    }
    /// Ab diesem Belegungswert gilt eine Zelle als Wand oder Möbel.
    static let occupiedThreshold = 65

    static func validatedGoal(
        x: Double,
        y: Double,
        yaw: Double,
        roomPolygon: [MapPoint],
        map: RobotMapSnapshot
    ) -> Result<SemanticNavigationGoal, NavigationGoalProblem> {
        guard x.isFinite, y.isFinite, let normalizedYaw = MapAngle.normalized(yaw) else {
            return .failure(.notFinite)
        }
        let point = MapPoint(x: x, y: y)
        guard SemanticGeometry.strictlyContains(point, in: roomPolygon) else {
            return .failure(.outsideRoom)
        }
        guard map.contains(point) else {
            return .failure(.outsideMap)
        }
        switch map.clearance(
            around: point,
            radius: minimumClearanceMeters,
            occupiedThreshold: occupiedThreshold
        ) {
        case .free:
            return .success(SemanticNavigationGoal(x: x, y: y, yaw: normalizedYaw))
        case .occupiedCellNearby:
            return .failure(.tooCloseToObstacle)
        case .unknownCellNearby:
            return .failure(.tooCloseToUnknown)
        }
    }

    /// Derselbe Raum (gleiche ID, gleicher Name, gleiche Farbe und Fläche)
    /// mit neuem oder ohne Fahrziel. `upsert_room` mit dieser ID ersetzt den
    /// gespeicherten Raum (Ereignis `room_updated`); ohne Fahrziel fehlt
    /// `navigation_goal` im Befehl, der Raum hat danach keins mehr.
    static func room(
        _ room: SemanticRoom,
        withGoal goal: SemanticNavigationGoal?
    ) throws -> SemanticRoom {
        try SemanticRoom(
            id: room.id,
            name: room.name,
            color: room.color,
            polygon: room.polygon,
            navigationGoal: goal
        )
    }
}

/// Signale für die Raumfahrt-Knöpfe (Momentaufnahme des Controllers).
struct RoomDriveSignals: Equatable {
    var connectionUp: Bool
    /// `nil`: unbekannt oder veraltet.
    var estopActive: Bool?
    var estopIsFresh: Bool
    /// Wert von `/localization/ready`, nur solange frisch; sonst `nil`.
    var localizationReady: Bool?
    var missionStatus: MissionStatus?
    var missionStatusIsFresh: Bool
    var driveRequestPending: Bool
    var cancelRequestPending: Bool
    /// Punkt von Amadeus, wie die Karte ihn zeigt (`.hidden`, solange keine
    /// frische Position da ist). „Hinfahren“ braucht einen frischen,
    /// bestätigten Punkt (`RoomDrivePolicy.robotPoseBlockingReason`); steht
    /// Amadeus damit schon am Fahrziel eines Raums, ist „Hinfahren“ zu diesem
    /// Raum gesperrt (`RoomDrivePolicy.alreadyAtGoalReason`).
    var robotPoseMarker: RobotPoseMarkerState = .hidden
    /// Eine eigene Raumänderung (`upsert_room`, `delete_room`) wartet auf
    /// die Bestätigung des Raumspeichers. Ihre neue Revision bräche eine eben
    /// gestartete Raumfahrt ab.
    var roomWritePending = false
}

/// Ergebnis einer eigenen Anfrage an den mission_manager, gelesen aus
/// `status_json` (dort gibt es keine request_id).
enum MissionRequestOutcome: Equatable, Sendable {
    case waiting
    case accepted
    case rejected(String)
}

/// Reine Regeln für „Hinfahren“ und „Fahrt abbrechen“ im Reiter „Karte“.
/// Wie im Reiter „Steuerung“: Ein gesendeter Frame ist keine Bestätigung,
/// Annahme und Ablehnung kommen nur über `status_json`, und nichts wird
/// automatisch wiederholt.
enum RoomDrivePolicy {
    static let missionStatusMaximumAge: TimeInterval = 2.5
    static let confirmationTimeout: TimeInterval = 2.5
    static let idleStates: Set<String> = ["idle", "success", "failed", "canceled"]
    static let finishedStates: Set<String> = ["success", "failed", "canceled"]

    /// `{"type":"go_to_room","room":<Name>,"room_id":<ID>}`; nur für Räume
    /// mit Fahrziel.
    static func goToRoomCommand(for room: SemanticRoom) -> RobotCommand? {
        guard room.navigationGoal != nil else { return nil }
        return RobotCommand(type: "go_to_room", room: room.name, roomID: room.id)
    }

    /// `{"type":"cancel"}`
    static var cancelCommand: RobotCommand {
        RobotCommand(type: "cancel")
    }

    /// Ein gespeichertes Fahrziel, das die Freiraumprüfung nicht mehr
    /// besteht (z. B. vor der Änderung auf 60 cm gesetzt).
    static var storedGoalTooTightReason: String {
        "Fahrziel zu eng (mindestens \(NavigationGoalPolicy.minimumClearanceCentimeters) cm frei) – bitte neu setzen"
    }

    /// Ein gespeichertes Fahrziel, das aus einem anderen Grund nicht mehr
    /// gilt (nicht im Raum, nicht in der Karte, ungültige Werte).
    static let storedGoalInvalidReason = "Fahrziel ungültig – bitte neu setzen"

    /// Prüft das gespeicherte Fahrziel eines Raums vor „Hinfahren“ mit
    /// derselben Regel wie beim Setzen (`NavigationGoalPolicy`) gegen die
    /// Live-Karte und den Raum. `nil`: Ziel gilt, oder der Raum hat keins
    /// (das meldet `blockingReason`).
    static func storedGoalIssue(for room: SemanticRoom, map: RobotMapSnapshot?) -> String? {
        guard let goal = room.navigationGoal else { return nil }
        guard let map else { return NavigationGoalProblem.mapUnavailable.localizedDescription }
        switch NavigationGoalPolicy.validatedGoal(
            x: goal.x,
            y: goal.y,
            yaw: goal.yaw,
            roomPolygon: room.polygon,
            map: map
        ) {
        case .success:
            return nil
        case .failure(.tooCloseToObstacle), .failure(.tooCloseToUnknown):
            return storedGoalTooTightReason
        case .failure:
            return storedGoalInvalidReason
        }
    }

    /// Warum „Hinfahren“ gerade gesperrt ist, ohne Raumbezug, oder `nil`:
    /// verbunden, NOT-AUS frisch und frei, Standort frisch bestätigt,
    /// frischer Missionsstatus ohne laufende Mission, keine eigene Anfrage
    /// und keine eigene Raumänderung offen, dazu ein frischer, bestätigter
    /// Punkt von Amadeus auf der Live-Karte (`robotPoseBlockingReason`).
    static func blockingReason(_ signals: RoomDriveSignals) -> String? {
        guard signals.connectionUp else {
            return "Keine Verbindung zu Amadeus."
        }
        guard signals.estopIsFresh, let estopActive = signals.estopActive else {
            return "NOT-AUS-Zustand unbekannt."
        }
        guard !estopActive else {
            return "NOT-AUS ist aktiv."
        }
        guard signals.localizationReady == true else {
            return "Standort nicht bestätigt."
        }
        guard signals.missionStatusIsFresh, let status = signals.missionStatus else {
            return "Kein aktueller Missionsstatus."
        }
        guard !signals.cancelRequestPending, status.cancelPending != true else {
            return "Abbruch läuft."
        }
        guard idleStates.contains(status.state ?? "") else {
            return "Eine Fahrt läuft."
        }
        guard !signals.driveRequestPending else {
            return "Auftrag gesendet – warte auf Bestätigung."
        }
        guard !signals.roomWritePending else {
            return roomWritePendingReason
        }
        return robotPoseBlockingReason(signals.robotPoseMarker)
    }

    /// Eine eigene Raumänderung wartet noch auf den Raumspeicher. Käme ihre
    /// neue Revision erst nach dem Start an, bräche der mission_manager die
    /// Fahrt ab („Kartenfingerprint oder Revision hat sich geaendert“).
    static let roomWritePendingReason = "Ein Raum wird gerade gespeichert – erst danach hinfahren."

    /// „Hinfahren“ braucht eine frische, bestätigte Position von Amadeus auf
    /// der Live-Karte (`.visible(_, .confirmed)`): Nur mit ihr lässt sich
    /// prüfen, ob Amadeus schon am Fahrziel steht. Ohne sie (veraltete
    /// Position, anderer Frame, außerhalb der Karte) liefe die Sperre „schon
    /// am Fahrziel“ ins Leere; Nav2 meldete womöglich sofort „erreicht“, und
    /// nichts führe (K-6b). Deshalb fail-closed: ohne Punkt gesperrt.
    static func robotPoseBlockingReason(_ marker: RobotPoseMarkerState) -> String? {
        switch marker {
        case .visible(_, .confirmed):
            return nil
        case .visible:
            return "Standort nicht bestätigt."
        case .outsideMap:
            return "Die Position von Amadeus liegt außerhalb der Karte."
        case .hidden:
            return "Keine aktuelle Position von Amadeus."
        }
    }

    /// Wie `blockingReason(_:)`, dazu der Raum: Er braucht ein Fahrziel, das
    /// gespeicherte Ziel muss gegen die Live-Karte `map` noch gelten, und
    /// Amadeus darf nicht schon dort stehen (sonst meldet Nav2 sofort
    /// „erreicht“, und nichts fährt).
    static func blockingReason(
        _ signals: RoomDriveSignals,
        room: SemanticRoom,
        map: RobotMapSnapshot?
    ) -> String? {
        if let reason = blockingReason(signals) {
            return reason
        }
        guard room.navigationGoal != nil else {
            return "„\(room.name)“ hat kein Fahrziel."
        }
        if let issue = storedGoalIssue(for: room, map: map) {
            return issue
        }
        return alreadyAtGoalReason(for: room, robotPose: signals.robotPoseMarker)
    }

    /// Zieltoleranzen von Nav2 auf Amadeus: `general_goal_checker`
    /// (`nav2_controller::SimpleGoalChecker`) in
    /// `src/robot_navigation/config/nav2_params_real.yaml`. Die Raumfahrt
    /// lädt dieses Realprofil; `nav2_raumfahrt.yaml` ändert die Toleranzen
    /// nicht. Steht Amadeus innerhalb beider Toleranzen am Fahrziel, meldet
    /// Nav2 sofort „erreicht“, ohne zu fahren (K-6b am 08.12.2026: jedes
    /// „Hinfahren“ endete sofort mit „Noch 0.00 m bis zum Raumziel“). Der
    /// Test `goalTolerancesMatchTheNav2ProfileOfTheRoomDrive` liest die
    /// YAML-Dateien und vergleicht.
    static let goalToleranceXYMeters = 0.15
    static let goalToleranceYawRadians = 0.40

    /// Steht Amadeus schon am Fahrziel? Nur mit frischer, bestätigter
    /// Position (`.visible(_, .confirmed)`); ohne frische Position
    /// (`.hidden`), ohne Bestätigung oder außerhalb der Karte: nein – dann
    /// sperrt „Hinfahren“ schon `robotPoseBlockingReason`. Gerechnet
    /// wie im SimpleGoalChecker: Abstand höchstens 0,15 m und kürzester
    /// Winkelabstand höchstens 0,40 rad (auch über ±π hinweg).
    static func isAlreadyAtGoal(
        robotPose: RobotPoseMarkerState,
        goal: SemanticNavigationGoal
    ) -> Bool {
        guard case .visible(let pose, .confirmed) = robotPose, goal.isFinite else {
            return false
        }
        let dx = pose.position.x - goal.x
        let dy = pose.position.y - goal.y
        guard dx * dx + dy * dy <= goalToleranceXYMeters * goalToleranceXYMeters,
              let yawDifference = MapAngle.normalized(goal.yaw - pose.yaw) else {
            return false
        }
        return abs(yawDifference) <= goalToleranceYawRadians
    }

    /// „Amadeus steht schon am Fahrziel von „<Raum>“.“, sonst `nil` (auch für
    /// Räume ohne Fahrziel).
    static func alreadyAtGoalReason(
        for room: SemanticRoom,
        robotPose: RobotPoseMarkerState
    ) -> String? {
        guard let goal = room.navigationGoal,
              isAlreadyAtGoal(robotPose: robotPose, goal: goal) else {
            return nil
        }
        return "Amadeus steht schon am Fahrziel von „\(room.name)“."
    }

    static func canDrive(
        _ signals: RoomDriveSignals,
        to room: SemanticRoom,
        map: RobotMapSnapshot?
    ) -> Bool {
        blockingReason(signals, room: room, map: map) == nil
    }

    /// „Fahrt abbrechen“: verbunden, der letzte Status (auch ein veralteter)
    /// meldet eine laufende Mission, und kein Abbruch ist offen.
    static func canCancel(_ signals: RoomDriveSignals) -> Bool {
        guard signals.connectionUp, let status = signals.missionStatus else { return false }
        return status.state == "running" &&
            status.cancelPending != true &&
            !signals.cancelRequestPending
    }

    /// Der Status meldet eine laufende Raumfahrt (`running` mit
    /// `go_to_room`); auch ein veralteter Status zählt.
    static func isRunningRoomDrive(_ status: MissionStatus?) -> Bool {
        status?.state == "running" && status?.activeCommand?.type == "go_to_room"
    }

    /// Jede Änderung der Raumbeschriftung (neue Revision) bricht eine
    /// laufende Raumfahrt ab: Der mission_manager meldet dann
    /// „Kartenfingerprint oder Revision hat sich geaendert“ und bricht die
    /// Nav2-Fahrt ab. Räume und Fahrziele sind deshalb gesperrt, solange der
    /// letzte Status (auch veraltet) eine laufende Raumfahrt meldet, eine
    /// eigene „Hinfahren“-Anfrage offen ist oder nach einem Verbindungsende
    /// unbekannt ist, ob Amadeus fährt (`driveStateUnknown`). Andere
    /// Aufträge bricht eine Raumänderung nicht ab; sie sperren nichts.
    static func roomEditLockReason(
        missionStatus: MissionStatus?,
        driveRequestPending: Bool,
        driveStateUnknown: Bool
    ) -> String? {
        if driveStateUnknown {
            return roomEditLockedUnknownDriveReason
        }
        if driveRequestPending || isRunningRoomDrive(missionStatus) {
            return roomEditLockedWhileDrivingReason
        }
        return nil
    }

    static let roomEditLockedWhileDrivingReason =
        "Während einer Raumfahrt sind Räume und Fahrziele gesperrt: Eine Änderung würde die Fahrt abbrechen."
    static let roomEditLockedUnknownDriveReason =
        "Ob Amadeus fährt, ist unbekannt. Räume und Fahrziele bleiben gesperrt, bis wieder ein Status kommt."

    /// Angenommen ist der Auftrag, wenn der Status ihn als aktiven Auftrag
    /// laufen lässt oder ihn neu beendet meldet (nicht schon vor dem Senden
    /// so gemeldet); abgelehnt bei einer neuen Ablehnung.
    static func outcome(
        of requested: RobotCommand,
        baseline: MissionStatus?,
        current: MissionStatus
    ) -> MissionRequestOutcome {
        if let rejection = newRejection(baseline: baseline, current: current) {
            return .rejected(rejection)
        }
        guard current.activeCommand == requested, let state = current.state else {
            return .waiting
        }
        if state == "running" {
            return .accepted
        }
        if finishedStates.contains(state),
           !(baseline?.activeCommand == requested && baseline?.state == state) {
            return .accepted
        }
        return .waiting
    }

    /// Abbruch: angenommen, sobald der Status ihn meldet oder keine Mission
    /// mehr läuft; abgelehnt bei einer neuen Ablehnung.
    static func cancelOutcome(
        baseline: MissionStatus?,
        current: MissionStatus
    ) -> MissionRequestOutcome {
        if current.cancelPending == true {
            return .accepted
        }
        if let state = current.state, state != "running" {
            return .accepted
        }
        if let rejection = newRejection(baseline: baseline, current: current) {
            return .rejected(rejection)
        }
        return .waiting
    }

    static func stateLabel(_ state: String?) -> String {
        switch state {
        case "idle":
            return "bereit"
        case "running":
            return "läuft"
        case "success":
            return "fertig"
        case "failed":
            return "fehlgeschlagen"
        case "canceled":
            return "abgebrochen"
        default:
            return state ?? "unbekannt"
        }
    }

    /// Eine Zeile aus Zustand, Phase und Meldung, ohne Doppelungen.
    static func statusLine(_ status: MissionStatus?, isFresh: Bool) -> String {
        guard let status else {
            return "Noch kein Missionsstatus."
        }
        let label = stateLabel(status.state)
        let message = (status.message ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let phase = (status.phase ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        var parts = [label]
        if !phase.isEmpty,
           !label.localizedCaseInsensitiveContains(phase),
           !message.localizedCaseInsensitiveContains(phase) {
            parts.append(phase)
        }
        if !message.isEmpty, message.caseInsensitiveCompare(label) != .orderedSame {
            parts.append(message)
        }
        let line = parts.joined(separator: " · ")
        return isFresh ? line : "Veraltet – " + line
    }

    private static func newRejection(
        baseline: MissionStatus?,
        current: MissionStatus
    ) -> String? {
        let rejection = (current.lastRejection ?? "")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let previous = (baseline?.lastRejection ?? "")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        guard !rejection.isEmpty, rejection != previous else { return nil }
        return rejection
    }
}

/// Was der Reiter „Karte“ an der Stelle des NOT-AUS zeigt. Maßgeblich ist,
/// welche Verbindung jetzt senden kann (`MapEmergencyStopPolicy.presentation`).
enum MapEmergencyStopPresentation: Equatable, Sendable {
    /// NOT-AUS-Knopf über die Kartenverbindung: Sie ist verbunden, und
    /// `/safety/estop` kam auf ihr an.
    case mapConnection
    /// NOT-AUS-Knopf über die Steuerverbindung (wie im Reiter „Steuerung“):
    /// Die Kartenverbindung kann gerade nicht senden, die Steuerverbindung
    /// schon (verbunden, Sicherheitsknoten gemeldet).
    case controlConnection
    /// Ein Sicherheitsknoten wurde gesehen, aber gerade kann keine
    /// Verbindung senden: gesperrter NOT-AUS „NOT-AUS: keine Verbindung“,
    /// sichtbar, nie bedienbar.
    case noConnection
    /// Kein Sicherheitsknoten gesehen: Hinweis, dass der Knopf hier nicht
    /// wirkt (so in der Handkartierung).
    case unavailableNotice
}

/// Was ein Tippen auf den NOT-AUS-Knopf bewirkt.
enum MapEmergencyStopTap: Equatable, Sendable {
    /// Sofort auslösen, ohne Rückfrage.
    case trigger
    /// Rückfrage „NOT-AUS freigeben?“; erst „Freigeben“ sendet.
    case askToRelease
}

/// Zeile unter dem NOT-AUS-Knopf der Kartenverbindung.
enum MapEmergencyStopStatus: Equatable, Sendable {
    case offline
    case waiting
    case active
    case clear

    var text: String {
        switch self {
        case .offline:
            return "Software-Not-Aus offline"
        case .waiting:
            return "Warte auf Sicherheitsstatus"
        case .active:
            return "Software-Not-Aus ist aktiv"
        case .clear:
            return "Sicherheitsstatus frei"
        }
    }
}

/// NOT-AUS im Reiter „Karte“. Auslösen (`true`) geht sofort und ohne
/// Rückfrage über die Verbindung, die gerade senden kann; Freigeben
/// (`false`) nur nach der Rückfrage, nur über dieselbe, weiterhin angezeigte
/// Verbindung und nur bei dort frisch gemeldetem aktivem NOT-AUS
/// (`EstopRequestPolicy`, beim Senden erneut geprüft). Die App gibt nie
/// selbst frei.
enum MapEmergencyStopPolicy {
    /// Wie im Reiter „Steuerung“ (safety_monitor sendet alle 0,2 s).
    static let estopMaximumAge: TimeInterval = 2.5
    static let requestConfirmationTimeout: TimeInterval = 2.5
    /// Meldet sich `/safety/estop` auf einer neu geöffneten Kartenverbindung
    /// so lange nicht, gilt der Empfänger als weg (z. B. Handkartierung).
    static let receiverForgetInterval: TimeInterval = 5
    /// Aufschrift des gesperrten NOT-AUS (`MapEmergencyStopPresentation.noConnection`).
    static let noConnectionText = "NOT-AUS: keine Verbindung"

    /// Wer kann jetzt senden? Zuerst die Kartenverbindung (verbunden,
    /// `/safety/estop` auf ihr empfangen), sonst die Steuerverbindung
    /// (verbunden, Sicherheitsknoten gemeldet). Kann keine senden, wurde aber
    /// auf einer von beiden ein Sicherheitsknoten gesehen: gesperrter
    /// NOT-AUS „keine Verbindung“, nie ausgeblendet. Nie gesehen (z. B.
    /// Handkartierung): der bisherige Hinweis.
    static func presentation(
        mapCanSend: Bool,
        controlCanSend: Bool,
        mapReceiverSeen: Bool,
        controlReceiverSeen: Bool
    ) -> MapEmergencyStopPresentation {
        if mapCanSend {
            return .mapConnection
        }
        if controlCanSend {
            return .controlConnection
        }
        if mapReceiverSeen || controlReceiverSeen {
            return .noConnection
        }
        return .unavailableNotice
    }

    /// Ein Tippen löst aus. Nur bei frisch gemeldetem aktivem NOT-AUS der
    /// angezeigten Verbindung (`estopActive == true`; veraltet ist `nil`)
    /// fragt es stattdessen, ob freigegeben werden soll.
    static func tapAction(estopActive: Bool?) -> MapEmergencyStopTap {
        estopActive == true ? .askToRelease : .trigger
    }

    /// Über welche Verbindung die bestätigte Freigabe gesendet wird: nur über
    /// die Verbindung, für die gefragt wurde, solange sie noch angezeigt wird
    /// und dort frisch ein aktiver NOT-AUS gemeldet ist. Sonst `nil`: nichts
    /// senden. Der Controller prüft beim Senden noch einmal.
    static func releaseRoute(
        confirmedFor target: MapEmergencyStopPresentation,
        current: MapEmergencyStopPresentation,
        mapEstopFreshlyActive: Bool,
        controlEstopFreshlyActive: Bool
    ) -> MapEmergencyStopPresentation? {
        guard target == current else { return nil }
        switch target {
        case .mapConnection:
            return mapEstopFreshlyActive ? .mapConnection : nil
        case .controlConnection:
            return controlEstopFreshlyActive ? .controlConnection : nil
        case .noConnection, .unavailableNotice:
            return nil
        }
    }

    /// Der gemerkte Empfänger erlischt erst, wenn eine neu geöffnete
    /// Verbindung `receiverForgetInterval` lang keinen NOT-AUS-Zustand
    /// geliefert hat. Ohne Verbindung bleibt er (gesperrter NOT-AUS
    /// „keine Verbindung“, wenn auch die Steuerverbindung nicht senden kann).
    static func shouldForgetReceiver(
        receiverSeen: Bool,
        receiverOnConnection: Bool,
        connectionOpenedAt: Date?,
        now: Date
    ) -> Bool {
        guard receiverSeen, !receiverOnConnection, let connectionOpenedAt else {
            return false
        }
        return now.timeIntervalSince(connectionOpenedAt) >= receiverForgetInterval
    }

    /// Bedienbar nur auf einer Verbindung, auf der sich der NOT-AUS gemeldet hat.
    static func canSend(connectionUp: Bool, receiverOnConnection: Bool) -> Bool {
        connectionUp && receiverOnConnection
    }

    static func status(
        connectionUp: Bool,
        receiverOnConnection: Bool,
        estopIsFresh: Bool,
        estopActive: Bool?
    ) -> MapEmergencyStopStatus {
        guard connectionUp else { return .offline }
        guard receiverOnConnection, estopIsFresh, let estopActive else { return .waiting }
        return estopActive ? .active : .clear
    }
}

// MARK: - Kartenleiste unter der Karte (nach K-6b, 08.12.2026)
//
// Am Roboter (K-6b) schienen „Fahrziel setzen“ und „Hinfahren“ ohne Wirkung:
// Gewählt wurde auf der Karte, aber Anleitung, Prüfgrund (z. B. weniger als
// 60 cm frei), Speichern und Ergebnis standen über der Karte, außer Sicht.
// Die Kartenleiste direkt unter der Karte ist deshalb der eine Ort für die
// Rückmeldung zur Karte. Welche Zeile sie zeigt, entscheidet allein
// `MapActionBarPolicy`; die Ansicht zeichnet nur und sendet nur über die
// bestehenden Wege des Controllers (Fahrziel `updateNavigationGoal`, Raum
// `upsertRoom`, Fahrt `driveToRoom` und `cancelRoomDrive`).

/// Ende einer Raumfahrt, wie der Missionsstatus es meldet.
struct RoomDriveOutcome: Equatable, Sendable {
    enum Result: Equatable, Sendable {
        /// `success`
        case arrived
        /// `canceled` (Abbruch aus der App, NOT-AUS)
        case canceled
        /// `failed`
        case failed

        init?(missionState: String) {
            switch missionState {
            case "success":
                self = .arrived
            case "canceled":
                self = .canceled
            case "failed":
                self = .failed
            default:
                return nil
            }
        }
    }

    let roomName: String
    let roomID: String?
    let result: Result
    /// Meldung des mission_manager beim Ende, ohne Leerraum am Rand.
    let message: String
    /// Uhr der App beim Empfang des ersten Status mit diesem Ende.
    let finishedAt: Date

    var text: String {
        switch result {
        case .arrived:
            return "Angekommen in „\(roomName)“"
        case .canceled:
            return message.isEmpty ? "Fahrt beendet" : "Fahrt beendet: \(message)"
        case .failed:
            return message.isEmpty ? "Fahrt fehlgeschlagen" : "Fahrt fehlgeschlagen: \(message)"
        }
    }
}

/// Merkt sich den zuletzt empfangenen Missionsstatus einer Verbindung und
/// meldet das Ende einer Raumfahrt genau einmal: wenn ein Status `success`,
/// `failed` oder `canceled` für einen `go_to_room` meldet und der Status davor
/// anders aussah (Zustand oder Auftrag). Meist ist das der Übergang aus
/// `running`. Ein kurzes `running`, das die App nicht empfangen hat (Status
/// mit queue_length 1), wird nur bemerkt, wenn der Status davor anders aussah
/// (z. B. `idle` oder eine Fahrt in einen anderen Raum). Grenze: Endet eine
/// zweite Fahrt in denselben Raum genauso wie die vorige und kam ihr
/// `running` nicht an, meldet er nichts – der Status trägt keine Kennung der
/// Fahrt (dieselbe Grenze hat `RoomDrivePolicy.outcome`). Den häufigsten
/// Fall, Amadeus steht schon am Ziel, sperrt `RoomDrivePolicy` vorher.
/// Wiederholte gleiche Status melden nichts neu, andere Aufträge (Erkunden,
/// Greifen) nie. Der erste Status einer Verbindung meldet kein Ende (wann es
/// war, ist unbekannt), außer nach einer unterbrochenen Raumfahrt
/// (`resume(after:)`).
struct RoomDriveOutcomeTracker: Equatable, Sendable {
    private struct Observation: Equatable, Sendable {
        let state: String?
        let command: RobotCommand?
    }

    private var last: Observation?

    init() {}

    /// Nach einer unterbrochenen Raumfahrt (`InterruptedRoomDrive`): Der
    /// erste Status der neuen Verbindung wird mit dem letzten Status vor der
    /// Lücke verglichen, als wäre die Verbindung nie abgebrochen. So wird ein
    /// Ende in der Lücke noch gemeldet (lief die Fahrt, oder meldet der
    /// Roboter nach einer unbestätigten Anfrage ein anderes Ende als
    /// vorher), ein schon vorher gemeldetes Ende aber nicht noch einmal. Wirkt
    /// nur vor dem ersten Status dieser Verbindung und nur, wenn vor der
    /// Lücke ein Status ankam.
    mutating func resume(after interrupted: InterruptedRoomDrive) {
        guard last == nil, interrupted.lastState != nil else { return }
        last = Observation(state: interrupted.lastState, command: interrupted.lastCommand)
    }

    mutating func observe(_ status: MissionStatus, at now: Date) -> RoomDriveOutcome? {
        let current = Observation(state: status.state, command: status.activeCommand)
        let previous = last
        last = current
        guard let previous, previous != current,
              let state = status.state,
              let result = RoomDriveOutcome.Result(missionState: state),
              let command = status.activeCommand,
              command.type == "go_to_room" else {
            return nil
        }
        return RoomDriveOutcome(
            roomName: MapActionBarPolicy.roomName(of: command),
            roomID: command.roomID,
            result: result,
            message: MapActionBarPolicy.trimmed(status.message),
            finishedAt: now
        )
    }
}

/// Raumfahrt, deren Stand mit dem Ende einer Kartenverbindung unbekannt
/// wurde: Der letzte Status meldete sie als laufend (`running` mit
/// `go_to_room`, auch veraltet), oder eine eigene „Hinfahren“-Anfrage war
/// noch unbestätigt (der Roboter kann sie angenommen haben). Ob Amadeus
/// fährt, ist unbekannt, bis eine neue Verbindung einen gültigen
/// Missionsstatus liefert; bis dahin zeigt die Kartenleiste das, und Räume
/// bleiben gesperrt.
struct InterruptedRoomDrive: Equatable, Sendable {
    /// Der Raumauftrag (Name für die Kartenleiste).
    let command: RobotCommand
    /// Letzter Missionsstatus, den die App vor der Lücke empfing (Zustand
    /// und Auftrag). Mit ihm vergleicht `RoomDriveOutcomeTracker` den ersten
    /// Status der neuen Verbindung (`resume(after:)`), als wäre die
    /// Verbindung nie abgebrochen.
    let lastState: String?
    let lastCommand: RobotCommand?

    /// Beim Verbindungsende aus dem letzten Missionsstatus und einer noch
    /// unbestätigten eigenen „Hinfahren“-Anfrage; `nil`, wenn weder eine
    /// Raumfahrt lief noch eine solche Anfrage offen war.
    init?(lastStatus: MissionStatus?, unconfirmedDrive: RobotCommand? = nil) {
        if RoomDrivePolicy.isRunningRoomDrive(lastStatus), let command = lastStatus?.activeCommand {
            self.command = command
        } else if let command = unconfirmedDrive, command.type == "go_to_room" {
            self.command = command
        } else {
            return nil
        }
        lastState = lastStatus?.state
        lastCommand = lastStatus?.activeCommand
    }

    var roomName: String { MapActionBarPolicy.roomName(of: command) }

    /// Liefert eine neu geöffnete Verbindung so lange gar keinen
    /// Missionsstatus, läuft dort kein Raumfahrt-Betrieb mehr (der Status
    /// kommt sonst alle 0,2 s, gespeichert für neue Abonnenten); die
    /// unterbrochene Fahrt wird dann nicht mehr gezeigt.
    static let forgetInterval: TimeInterval = 5

    /// Ohne offene Verbindung nie; mit Missionsstatus (gültig oder nicht)
    /// auf der neuen Verbindung nie.
    static func shouldForget(
        missionStatusSeen: Bool,
        connectionOpenedAt: Date?,
        now: Date
    ) -> Bool {
        guard !missionStatusSeen, let openedAt = connectionOpenedAt else { return false }
        return now.timeIntervalSince(openedAt) > forgetInterval
    }
}

/// Rückmeldung zur eigenen Anfrage an den mission_manager („Hinfahren“,
/// „Fahrt abbrechen“) für die Kartenleiste.
enum MapDriveRequestNotice: Equatable, Sendable {
    /// Gesendet; die Bestätigung im Missionsstatus steht aus.
    case waiting(String)
    /// Nicht gesendet, abgelehnt oder unbestätigt; `at`: Uhr der App bei der
    /// Meldung.
    case problem(String, at: Date)

    static func waitingText(driveTo roomName: String) -> String {
        "„Hinfahren: \(roomName)“ gesendet – warte auf Bestätigung …"
    }

    static let cancelWaitingText = "Abbruch gesendet – warte auf Bestätigung …"
}

/// Schreibzustand des Raumspeichers, wie ihn die Kartenleiste braucht
/// (Abbild von `SemanticMapWriteState`).
enum MapWriteObservation: Equatable, Sendable {
    case idle
    case pending
    case succeeded
    /// Abgelehnt oder nicht gesendet (Grund).
    case failed(String)
    /// Ergebnis unbekannt (Zeitgrenze, Verbindungsende); Grund.
    case unknown(String)
}

/// Rückmeldung der Kartenleiste zum letzten eigenen Speichern: ein Fahrziel
/// setzen oder entfernen (`updateNavigationGoal`) oder einen neuen Raum
/// speichern (`upsertRoom`).
struct MapWriteFeedback: Equatable, Sendable {
    enum Kind: Equatable, Sendable {
        case setGoal
        case removeGoal
        case saveRoom
    }

    enum Phase: Equatable, Sendable {
        case saving
        case succeeded(at: Date)
        case failed(reason: String, at: Date)
        case unknown(reason: String, at: Date)
    }

    let kind: Kind
    let roomName: String
    let phase: Phase

    /// Grund, wenn der Controller die Änderung weder gesendet noch abgelehnt
    /// hat (kommt im Ablauf nicht vor; nie still übergehen).
    static let notSentReason = "Nicht gesendet."

    /// Direkt nach dem Aufruf des Controllers: offen heißt „wird gespeichert“;
    /// hat der Controller nichts gesendet, ist die Änderung sofort gescheitert.
    static func afterRequest(
        kind: Kind,
        roomName: String,
        observation: MapWriteObservation,
        now: Date
    ) -> MapWriteFeedback {
        let phase: Phase
        switch observation {
        case .pending:
            phase = .saving
        case let .failed(reason):
            phase = .failed(reason: reason, at: now)
        case let .unknown(reason):
            phase = .unknown(reason: reason, at: now)
        case .idle, .succeeded:
            phase = .failed(reason: notSentReason, at: now)
        }
        return MapWriteFeedback(kind: kind, roomName: roomName, phase: phase)
    }

    /// Gescheitert, bevor etwas gesendet wurde (Prüfung in der App).
    static func failed(
        kind: Kind,
        roomName: String,
        reason: String,
        now: Date
    ) -> MapWriteFeedback {
        MapWriteFeedback(kind: kind, roomName: roomName, phase: .failed(reason: reason, at: now))
    }

    /// Nächster Schreibzustand. Nur „wird gespeichert“ bekommt ein Ergebnis;
    /// ein Ergebnis bleibt, wie es ist. Wird die offene Änderung ohne Ergebnis
    /// verworfen („Erneut“, `idle`), verschwindet die Rückmeldung (`nil`).
    func observing(_ observation: MapWriteObservation, now: Date) -> MapWriteFeedback? {
        guard case .saving = phase else { return self }
        switch observation {
        case .pending:
            return self
        case .succeeded:
            return MapWriteFeedback(kind: kind, roomName: roomName, phase: .succeeded(at: now))
        case let .failed(reason):
            return MapWriteFeedback(kind: kind, roomName: roomName, phase: .failed(reason: reason, at: now))
        case let .unknown(reason):
            return MapWriteFeedback(kind: kind, roomName: roomName, phase: .unknown(reason: reason, at: now))
        case .idle:
            return nil
        }
    }

    var isSaving: Bool {
        if case .saving = phase { return true }
        return false
    }

    /// Zeitpunkt des Ergebnisses; `nil`, solange gespeichert wird.
    var resultAt: Date? {
        switch phase {
        case .saving:
            return nil
        case let .succeeded(at), let .failed(_, at), let .unknown(_, at):
            return at
        }
    }

    var text: String {
        switch (kind, phase) {
        case (.setGoal, .saving):
            return "Fahrziel für „\(roomName)“ wird gespeichert …"
        case (.removeGoal, .saving):
            return "Fahrziel von „\(roomName)“ wird entfernt …"
        case (.saveRoom, .saving):
            return "Raum „\(roomName)“ wird gespeichert …"
        case (.setGoal, .succeeded):
            return "Fahrziel für „\(roomName)“ gespeichert"
        case (.removeGoal, .succeeded):
            return "Fahrziel von „\(roomName)“ entfernt"
        case (.saveRoom, .succeeded):
            return "Raum „\(roomName)“ gespeichert"
        case let (.setGoal, .failed(reason, _)):
            return "Fahrziel nicht gespeichert: \(reason)"
        case let (.removeGoal, .failed(reason, _)):
            return "Fahrziel nicht entfernt: \(reason)"
        case let (.saveRoom, .failed(reason, _)):
            return "Raum nicht gespeichert: \(reason)"
        case let (.setGoal, .unknown(reason, _)):
            return "Fahrziel für „\(roomName)“: Ergebnis unbekannt – \(reason)"
        case let (.removeGoal, .unknown(reason, _)):
            return "Fahrziel von „\(roomName)“ entfernen: Ergebnis unbekannt – \(reason)"
        case let (.saveRoom, .unknown(reason, _)):
            return "Raum „\(roomName)“: Ergebnis unbekannt – \(reason)"
        }
    }
}

/// Was der Raumeditor gerade auf der Karte erwartet (Abbild der Phase in
/// `RobotMapView`).
enum MapEditorStep: Equatable, Sendable {
    case none
    /// Neuer Raum, Schritt 1: Fläche markieren.
    case drawingRoom(pointCount: Int)
    /// Neuer Raum, Schritt 2: Name (oben im Bereich „Räume“).
    case namingRoom
    /// Fahrziel auf der Karte wählen: für einen gespeicherten Raum oder in
    /// Schritt 3 eines neuen Raums (`isNewRoom`).
    case choosingGoal(roomName: String, isNewRoom: Bool, pointChosen: Bool)

    /// Kurzer Name der offenen Bearbeitung (für „pausiert“); `nil` ohne Editor.
    var title: String? {
        switch self {
        case .none:
            return nil
        case .drawingRoom, .namingRoom:
            return "Neuer Raum"
        case let .choosingGoal(roomName, isNewRoom, _):
            return isNewRoom ? "Neuer Raum „\(roomName)“" : "Fahrziel für „\(roomName)“"
        }
    }
}

/// a. Raumfahrt läuft.
struct MapActionBarDrive: Equatable, Sendable {
    enum Cancel: Equatable, Sendable {
        case none
        /// Eigene Abbruch-Anfrage gesendet, Bestätigung steht aus.
        case sent
        /// Der Roboter meldet den Abbruch (`cancel_pending`).
        case accepted
    }

    let roomName: String
    /// Meldung des mission_manager (z. B. „Noch 1.20 m bis zum Raumziel.“).
    let message: String
    /// Fortschritt 0 < p ≤ 1 für den Balken; `nil`: Balken ohne Wert.
    let progress: Double?
    /// Der letzte Status ist veraltet; ob Amadeus noch fährt, ist unbekannt.
    let isStale: Bool
    /// „Fahrt abbrechen“ ist bedienbar (`RoomDrivePolicy.canCancel`).
    let canCancel: Bool
    let cancel: Cancel
    /// Problem der eigenen Anfrage während der Fahrt (z. B. Abbruch abgelehnt).
    let requestProblem: String?
    /// Offener Raumeditor (`MapEditorStep.title`): Während der Fahrt ist er
    /// pausiert – Tippen auf die Karte ändert nichts, gespeichert wird
    /// nichts; „Verwerfen“ beendet ihn. `nil`: kein Editor offen.
    var pausedEditor: String? = nil

    var title: String {
        message.isEmpty ? "Fährt zu „\(roomName)“" : "Fährt zu „\(roomName)“ – \(message)"
    }

    var cancelNote: String? {
        switch cancel {
        case .none:
            return nil
        case .sent:
            return MapDriveRequestNotice.cancelWaitingText
        case .accepted:
            return "Abbruch angenommen – Amadeus hält an …"
        }
    }

    static let staleNote = "Kein aktueller Status – ob Amadeus noch fährt, ist unbekannt."
}

/// a. Die Kartenverbindung brach während einer Raumfahrt (oder vor der
/// Bestätigung von „Hinfahren“) ab; ob Amadeus fährt, ist unbekannt, bis eine
/// neue Verbindung einen Status liefert.
struct MapActionBarInterruptedDrive: Equatable, Sendable {
    let roomName: String
    /// Problem der eigenen Anfrage (z. B. Abbruch unbestätigt), solange zu zeigen.
    var requestProblem: String? = nil
    /// Offener Raumeditor, pausiert wie während der Fahrt (`MapEditorStep.title`).
    var pausedEditor: String? = nil

    var title: String {
        "Verbindung unterbrochen – ob Amadeus zu „\(roomName)“ fährt, ist unbekannt."
    }

    static let emergencyNote = "Im Notfall: Not-Halt am Roboter."
}

/// Kurze Meldung der Kartenleiste mit Zeitpunkt (Uhr der App), z. B. warum
/// ein offener Raumentwurf verworfen wurde.
struct MapActionBarNotice: Equatable, Sendable {
    let text: String
    let at: Date
}

/// Neuer Raum, Schritt 1, in der Kartenleiste (mit „Abbrechen“,
/// „Rückgängig“ und „Weiter“).
struct MapActionBarDrawing: Equatable, Sendable {
    let pointCount: Int
    let error: String?

    static let title = "Neuer Raum: Fläche markieren"
    static let instruction = "Tippe die Ecken des Raums der Reihe nach auf der Karte an, "
        + "mindestens drei. Danach „Weiter“."

    var countText: String {
        switch pointCount {
        case 0:
            return "Noch kein Eckpunkt"
        case 1:
            return "1 Eckpunkt"
        default:
            return "\(pointCount) Eckpunkte"
        }
    }
}

/// e. Fahrziel auf der Karte wählen.
struct MapActionBarGoalChoice: Equatable, Sendable {
    let roomName: String
    /// Schritt 3 eines neuen Raums (sonst ein gespeicherter Raum).
    let isNewRoom: Bool
    /// Ein gültiger Punkt ist gewählt.
    let pointChosen: Bool
    /// Grund des letzten ungültigen Tippens; der gewählte Punkt bleibt.
    let error: String?
    /// Warum gerade nicht gespeichert werden kann; `nil`: Speichern möglich.
    let editBlockedReason: String?

    var title: String { "Fahrziel für „\(roomName)“" }

    var instruction: String {
        pointChosen ? Self.pointChosenText : Self.tapText
    }

    static var tapText: String {
        "Tippe auf die Karte: eine freie Stelle im Raum, mindestens "
            + "\(NavigationGoalPolicy.minimumClearanceCentimeters) cm Platz ringsum."
    }

    static let pointChosenText = "Punkt gewählt. Blickrichtung einstellen, dann speichern."
}

/// f. Auf der Karte angetippter Raum.
struct MapActionBarRoom: Equatable, Sendable {
    enum Goal: Equatable, Sendable {
        case none
        case stored
        /// Das gespeicherte Fahrziel hält die Prüfung nicht mehr (Grund).
        case issue(String)
    }

    enum Drive: Equatable, Sendable {
        /// Kein Raumfahrt-Betrieb oder kein brauchbares Fahrziel: kein Knopf.
        case notOffered
        case ready
        /// Knopf gesperrt, mit Grund.
        case blocked(String)
    }

    let roomID: String
    let roomName: String
    let goal: Goal
    /// Die Wahl „Hier, wo Amadeus steht“ / „Auf der Karte wählen“ ist offen.
    let goalChoicesOpen: Bool
    /// Warum Fahrziele gerade nicht setzbar sind; `nil`: setzbar.
    let editBlockedReason: String?
    let drive: Drive

    var title: String { "„\(roomName)“ · \(goalLine)" }

    var goalLine: String {
        switch goal {
        case .none:
            return "Kein Fahrziel"
        case .stored:
            return "Fahrziel hinterlegt"
        case let .issue(reason):
            return reason
        }
    }

    var goalChoicesTitle: String { "Fahrziel für „\(roomName)“ setzen" }
}

/// Was die Kartenleiste zeigt (genau eins).
enum MapActionBarContent: Equatable, Sendable {
    /// a. Raumfahrt läuft (oder der letzte, veraltete Status meldet sie).
    case driving(MapActionBarDrive)
    /// a. Die Verbindung brach während einer Raumfahrt ab; Stand unbekannt.
    case driveInterrupted(MapActionBarInterruptedDrive)
    /// Eigene Fahrt-Anfrage: offen, oder ihr Problem (10 s).
    case driveRequest(MapDriveRequestNotice)
    /// b. Fahrt eben beendet (10 s).
    case driveFinished(RoomDriveOutcome)
    /// c. Fahrziel oder Raum wird gespeichert.
    case writing(MapWriteFeedback)
    /// d. Ergebnis des Speicherns (5 s).
    case writeResult(MapWriteFeedback)
    /// Meldung zum Raumeditor (10 s), z. B. Entwurf verworfen, weil sich die
    /// Kartenbasis geändert hat.
    case notice(String)
    /// e. Neuer Raum, Schritt 1.
    case drawingRoom(MapActionBarDrawing)
    /// e. Neuer Raum, Schritt 2 (Name oben).
    case namingRoom
    /// e. Fahrziel auf der Karte wählen.
    case choosingGoal(MapActionBarGoalChoice)
    /// f. Angetippter Raum.
    case room(MapActionBarRoom)
    /// g. Nichts gewählt (Hinweis).
    case hint(String)
}

/// Alles, was die Kartenleiste zum Entscheiden braucht (Momentaufnahme von
/// Controller und Ansicht).
struct MapActionBarInput {
    var now: Date
    /// Raumfahrt-Betrieb (Missionsstatus auf der Kartenverbindung).
    var roomDriveMode = false
    var missionStatus: MissionStatus? = nil
    var missionStatusIsFresh = false
    /// „Fahrt abbrechen“ ist jetzt möglich (`RoomDrivePolicy.canCancel`).
    var canCancelDrive = false
    /// Eigener Abbruch gesendet, noch nicht bestätigt.
    var cancelRequestPending = false
    var driveRequest: MapDriveRequestNotice? = nil
    var driveOutcome: RoomDriveOutcome? = nil
    /// Raumfahrt, die beim letzten Verbindungsende lief oder unbestätigt
    /// angefragt war (Stand unbekannt).
    var interruptedDrive: InterruptedRoomDrive? = nil
    var writeFeedback: MapWriteFeedback? = nil
    /// Letzte Handlung an Karte, Kartenleiste oder Raumliste; ältere
    /// Meldungen gelten damit als gesehen.
    var noticesDismissedAt: Date? = nil
    /// Meldung zum Raumeditor (z. B. Entwurf verworfen), 10 s.
    var editorNotice: MapActionBarNotice? = nil
    var editor: MapEditorStep = .none
    /// Grund des letzten ungültigen Tippens oder Speicherns im Editor.
    var editorError: String? = nil
    /// Die angezeigten Räume sind die Raumbeschriftung der Live-Karte. Sonst
    /// ist die Liste leer, weil Live-Karte und Raumbeschriftung (noch) nicht
    /// zusammenpassen – nicht, weil es keine Räume gäbe.
    var roomsKnown = true
    var hasRooms = true
    var selectedRoom: SemanticRoom? = nil
    /// `storedGoalIssue` des gewählten Raums.
    var selectedRoomGoalIssue: String? = nil
    /// Warum „Hinfahren“ zum gewählten Raum gesperrt ist; `nil`: frei.
    var selectedRoomDriveBlockingReason: String? = nil
    var goalChoicesOpen = false
    /// Warum Räume und Fahrziele gerade nicht bearbeitbar sind; `nil`: bearbeitbar.
    var roomEditBlockedReason: String? = nil
}

/// Entscheidet, was die Kartenleiste zeigt, in dieser Rangfolge:
/// a. laufende Raumfahrt (frischer Status `running` mit `go_to_room`; ist er
///    veraltet, dieselbe Zeile mit dem Hinweis, dass der Stand unbekannt ist,
///    denn „Fahrt abbrechen“ bleibt dann möglich), sonst eine beim
///    Verbindungsende unterbrochene Raumfahrt (Stand unbekannt). Ein offener
///    Raumeditor ist währenddessen pausiert und steht als Zeile mit
///    „Verwerfen“ darunter;
///    danach die eigene Fahrt-Anfrage (offen; Problem 10 s),
/// b. eben beendete Fahrt (10 s),
/// c. Fahrziel oder Raum wird gespeichert,
/// d. Ergebnis des Speicherns (5 s),
///    danach eine Meldung zum Raumeditor (10 s, z. B. Entwurf verworfen),
/// e. Raumeditor (Fläche, Name, Fahrziel wählen),
/// f. angetippter Raum,
/// g. Hinweis.
/// Zeitlich begrenzte Meldungen (b, d, Problem der Anfrage, Meldung zum
/// Editor) verschwinden auch, sobald der Mensch danach wieder etwas an Karte,
/// Kartenleiste oder Raumliste tut (`noticesDismissedAt`).
enum MapActionBarPolicy {
    static let driveNoticeSeconds: TimeInterval = 10
    static let writeResultSeconds: TimeInterval = 5
    static let editorNoticeSeconds: TimeInterval = 10

    static let hintRoomDrive = "Raum auf der Karte antippen: Fahrziel setzen oder hinfahren."
    static let hintRooms = "Raum auf der Karte antippen, um sein Fahrziel zu setzen."
    static let hintNoRooms = "Noch kein Raum auf dieser Karte. Lege oben unter „Räume“ einen an."
    /// Ohne Räume, wenn Räume gerade nicht angelegt werden können (z. B. die
    /// Raumbeschriftung ist nicht zum Bearbeiten freigegeben); der Grund steht
    /// oben unter „Räume“.
    static let hintNoRoomsLocked = "Noch kein Raum auf dieser Karte."
    /// Live-Karte und Raumbeschriftung passen (noch) nicht zusammen, z. B.
    /// nach einem Verbindungsende oder beim Start mit dem Offline-Stand: Ob
    /// es Räume gibt, ist dann unbekannt.
    static let hintRoomsUnknown = "Räume erscheinen, sobald Live-Karte und Raumbeschriftung da sind."
    static let namingRoomText = "Fläche markiert. Gib oben unter „Räume“ den Namen ein, dann "
        + "„Nur Fläche speichern“ oder „Fahrziel hinzufügen“."

    /// Zeile für einen offenen Raumeditor während einer Raumfahrt.
    static func pausedEditorText(_ title: String) -> String {
        "\(title): pausiert, bis die Fahrt endet."
    }

    /// Ist eine Meldung von `at` jetzt noch zu zeigen? Höchstens `seconds`
    /// lang und nur, solange der Mensch seitdem nichts Neues getan hat.
    static func isShowing(
        noticeAt at: Date,
        for seconds: TimeInterval,
        now: Date,
        dismissedAt: Date?
    ) -> Bool {
        guard now.timeIntervalSince(at) <= seconds else { return false }
        if let dismissedAt, dismissedAt > at {
            return false
        }
        return true
    }

    static func content(_ input: MapActionBarInput) -> MapActionBarContent {
        let requestProblem = shownRequestProblem(input)

        // a. Raumfahrt läuft.
        if let status = input.missionStatus,
           RoomDrivePolicy.isRunningRoomDrive(status),
           let command = status.activeCommand {
            let progress = status.progress.flatMap { value in
                value.isFinite && value > 0 ? min(1, value) : nil
            }
            let cancel: MapActionBarDrive.Cancel
            if status.cancelPending == true {
                cancel = .accepted
            } else if input.cancelRequestPending {
                cancel = .sent
            } else {
                cancel = .none
            }
            return .driving(MapActionBarDrive(
                roomName: roomName(of: command),
                message: trimmed(status.message),
                progress: input.missionStatusIsFresh ? progress : nil,
                isStale: !input.missionStatusIsFresh,
                canCancel: input.canCancelDrive,
                cancel: cancel,
                requestProblem: requestProblem,
                pausedEditor: input.editor.title
            ))
        }

        // a. Verbindung während einer Raumfahrt unterbrochen: Stand unbekannt,
        // bis eine neue Verbindung einen Status liefert.
        if input.missionStatus == nil, let interrupted = input.interruptedDrive {
            return .driveInterrupted(MapActionBarInterruptedDrive(
                roomName: interrupted.roomName,
                requestProblem: requestProblem,
                pausedEditor: input.editor.title
            ))
        }

        // Eigene Fahrt-Anfrage: offen, oder ihr Problem, solange zu zeigen.
        if let request = input.driveRequest {
            switch request {
            case .waiting:
                return .driveRequest(request)
            case .problem:
                if requestProblem != nil {
                    return .driveRequest(request)
                }
            }
        }

        // b. Fahrt eben beendet.
        if let outcome = input.driveOutcome,
           isShowing(
               noticeAt: outcome.finishedAt,
               for: driveNoticeSeconds,
               now: input.now,
               dismissedAt: input.noticesDismissedAt
           ) {
            return .driveFinished(outcome)
        }

        // c./d. Speichern und sein Ergebnis.
        if let feedback = input.writeFeedback {
            if feedback.isSaving {
                return .writing(feedback)
            }
            if let at = feedback.resultAt,
               isShowing(
                   noticeAt: at,
                   for: writeResultSeconds,
                   now: input.now,
                   dismissedAt: input.noticesDismissedAt
               ) {
                return .writeResult(feedback)
            }
        }

        // Meldung zum Raumeditor (z. B. Entwurf verworfen).
        if let notice = input.editorNotice,
           isShowing(
               noticeAt: notice.at,
               for: editorNoticeSeconds,
               now: input.now,
               dismissedAt: input.noticesDismissedAt
           ) {
            return .notice(notice.text)
        }

        // e. Raumeditor.
        switch input.editor {
        case let .drawingRoom(pointCount):
            return .drawingRoom(MapActionBarDrawing(pointCount: pointCount, error: input.editorError))
        case .namingRoom:
            return .namingRoom
        case let .choosingGoal(roomName, isNewRoom, pointChosen):
            return .choosingGoal(MapActionBarGoalChoice(
                roomName: roomName,
                isNewRoom: isNewRoom,
                pointChosen: pointChosen,
                error: input.editorError,
                editBlockedReason: input.roomEditBlockedReason
            ))
        case .none:
            break
        }

        // f. Angetippter Raum.
        if let room = input.selectedRoom {
            let goal: MapActionBarRoom.Goal
            if room.navigationGoal == nil {
                goal = .none
            } else if let issue = input.selectedRoomGoalIssue {
                goal = .issue(issue)
            } else {
                goal = .stored
            }
            let drive: MapActionBarRoom.Drive
            if input.roomDriveMode, goal == .stored {
                drive = input.selectedRoomDriveBlockingReason.map { .blocked($0) } ?? .ready
            } else {
                drive = .notOffered
            }
            return .room(MapActionBarRoom(
                roomID: room.id,
                roomName: room.name,
                goal: goal,
                goalChoicesOpen: input.goalChoicesOpen,
                editBlockedReason: input.roomEditBlockedReason,
                drive: drive
            ))
        }

        // g. Hinweis. Passen Live-Karte und Raumbeschriftung nicht zusammen,
        // ist unbekannt, ob es Räume gibt: nie „Noch kein Raum“ behaupten.
        if !input.roomsKnown {
            guard let reason = input.roomEditBlockedReason else {
                return .hint(hintRoomsUnknown)
            }
            return .hint("\(hintRoomsUnknown) \(reason)")
        }
        if !input.hasRooms {
            return .hint(input.roomEditBlockedReason == nil ? hintNoRooms : hintNoRoomsLocked)
        }
        return .hint(input.roomDriveMode ? hintRoomDrive : hintRooms)
    }

    /// Raumname eines `go_to_room`; ohne Namen „Raum“.
    static func roomName(of command: RobotCommand) -> String {
        let name = trimmed(command.room)
        return name.isEmpty ? "Raum" : name
    }

    static func trimmed(_ text: String?) -> String {
        (text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// Text eines Anfrage-Problems, solange es zu zeigen ist.
    private static func shownRequestProblem(_ input: MapActionBarInput) -> String? {
        guard case let .problem(text, at)? = input.driveRequest,
              isShowing(
                  noticeAt: at,
                  for: driveNoticeSeconds,
                  now: input.now,
                  dismissedAt: input.noticesDismissedAt
              ) else {
            return nil
        }
        return text
    }
}
