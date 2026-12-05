import Foundation
import Testing
@testable import Robotersteuerung

struct RobotMapProtocolTests {
    @Test
    func mapSubscriptionFramesContainOnlyTheRequiredFields() throws {
        let subscribe = try jsonObject(MapRosbridgeProtocol.subscribeFrame())
        #expect(Set(subscribe.keys) == [
            "op",
            "id",
            "topic",
            "throttle_rate",
            "queue_length"
        ])
        #expect(subscribe["op"] as? String == "subscribe")
        #expect(subscribe["id"] as? String == "amadeus-map")
        #expect(subscribe["topic"] as? String == "/map")
        #expect(subscribe["throttle_rate"] as? Int == 1_000)
        #expect(subscribe["queue_length"] as? Int == 1)

        let unsubscribe = try jsonObject(MapRosbridgeProtocol.unsubscribeFrame())
        #expect(Set(unsubscribe.keys) == ["op", "id", "topic"])
        #expect(unsubscribe["op"] as? String == "unsubscribe")
        #expect(unsubscribe["id"] as? String == "amadeus-map")
        #expect(unsubscribe["topic"] as? String == "/map")
    }

    @Test
    func decodesValidOccupancyGridPublish() throws {
        let frame = try mapFrame(
            width: 3,
            height: 2,
            resolution: 0.05,
            frameID: "map",
            cells: [-1, 0, 10, 50, 99, 100]
        )

        let decoded = try MapRosbridgeProtocol.decodeMap(from: frame)
        let map = try #require(decoded)
        #expect(map.width == 3)
        #expect(map.height == 2)
        #expect(abs(map.resolution - 0.05) < 0.000_001)
        #expect(map.frameID == "map")
        #expect(map.origin.positionX == -1.25)
        #expect(map.origin.positionY == 2.5)
        #expect(map.origin.orientationW == 1)
        #expect(map.cells == [-1, 0, 10, 50, 99, 100])
        #expect(
            map.contentFingerprint ==
                "0fd6cc5cb9d7a1afa477a651f8ecc247ebd85d24cddea8ad98fc71fdb773c4ac"
        )
        #expect(map.rgbaPixels().count == 3 * 2 * 4)
    }

    @Test
    func mapSocketRegistersSemanticAndMapManagerTopics() throws {
        let frames = try MapRosbridgeProtocol.connectionSetupFrames().map(jsonObject)
        #expect(frames.count == 7)
        #expect(frames.map { $0["op"] as? String } == [
            "advertise", "advertise", "subscribe", "subscribe", "subscribe",
            "advertise", "subscribe"
        ])
        #expect(frames[0]["topic"] as? String == "/robot_map_manager/command_json")
        #expect(frames[1]["topic"] as? String == "/semantic_map/command_json")
        #expect(frames[2]["topic"] as? String == "/map")
        #expect(frames[3]["topic"] as? String == "/robot_map_manager/status_json")
        #expect(frames[4]["topic"] as? String == "/semantic_map/status_json")
        #expect(frames[5]["topic"] as? String == "/kartierdienst/command_json")
        #expect(frames[6]["topic"] as? String == "/kartierdienst/status_json")
        #expect(frames[0]["type"] as? String == "std_msgs/String")
        #expect(frames[3]["id"] as? String == "amadeus-map-manager-status")
        #expect(frames[4]["id"] as? String == "amadeus-semantic-map-status")
        #expect(Set(frames[5].keys) == ["op", "topic", "type"])
        #expect(frames[5]["type"] as? String == "std_msgs/String")
        #expect(Set(frames[6].keys) == ["op", "id", "topic", "type", "queue_length"])
        #expect(frames[6]["id"] as? String == "amadeus-kartierdienst-status")
        #expect(frames[6]["type"] as? String == "std_msgs/String")
        #expect(frames[6]["queue_length"] as? Int == 1)
        // Die App sendet nie Fahrbefehle und liest keine Fernbedienung.
        for frame in frames {
            let topic = frame["topic"] as? String
            #expect(topic != "/cmd_vel")
            #expect(topic != "/joy")
        }
    }

    @Test
    func mapSocketTearsDownAllSemanticAndManagerRegistrations() throws {
        let frames = try MapRosbridgeProtocol.connectionTeardownFrames().map(jsonObject)
        #expect(frames.count == 7)
        #expect(frames.map { $0["op"] as? String } == [
            "unsubscribe", "unsubscribe", "unsubscribe", "unadvertise", "unadvertise",
            "unsubscribe", "unadvertise"
        ])
        #expect(frames.map { $0["topic"] as? String } == [
            "/map",
            "/robot_map_manager/status_json",
            "/semantic_map/status_json",
            "/robot_map_manager/command_json",
            "/semantic_map/command_json",
            "/kartierdienst/status_json",
            "/kartierdienst/command_json"
        ])
        #expect(frames[5]["id"] as? String == "amadeus-kartierdienst-status")
    }

    // MARK: Kartierdienst

    @Test
    func mappingServiceStartCommandCarriesStandingStillConfirmation() throws {
        let frame = try MapRosbridgeProtocol.mappingServiceCommandFrame(
            command: .start,
            requestID: "ios-kartierung-1",
            confirmedStandingStill: true
        )
        let outer = try jsonObject(frame)
        #expect(Set(outer.keys) == ["op", "topic", "msg"])
        #expect(outer["op"] as? String == "publish")
        #expect(outer["topic"] as? String == "/kartierdienst/command_json")
        #expect(try innerCommandText(frame) ==
            #"{"command":"starten","request_id":"ios-kartierung-1","steht_still":true}"#)
        let inner = try innerCommand(frame)
        #expect(Set(inner.keys) == ["command", "request_id", "steht_still"])
        #expect(inner["steht_still"] as? Bool == true)
    }

    @Test(arguments: [
        (MappingServiceCommand.finish, "fertig"),
        (MappingServiceCommand.abort, "abbrechen"),
        (MappingServiceCommand.closeMap, "karte_schliessen"),
        (MappingServiceCommand.status, "status")
    ])
    func mappingServiceOtherCommandsNeverCarryStandingStill(
        command: MappingServiceCommand,
        wireName: String
    ) throws {
        let frame = try MapRosbridgeProtocol.mappingServiceCommandFrame(
            command: command,
            requestID: "ios-kartierung-2"
        )
        #expect(try jsonObject(frame)["topic"] as? String == "/kartierdienst/command_json")
        #expect(try innerCommandText(frame) ==
            #"{"command":"\#(wireName)","request_id":"ios-kartierung-2"}"#)
        #expect(Set(try innerCommand(frame).keys) == ["command", "request_id"])

        #expect(throws: MapRosbridgeProtocolError.invalidCommand) {
            try MapRosbridgeProtocol.mappingServiceCommandFrame(
                command: command,
                requestID: "ios-kartierung-2",
                confirmedStandingStill: true
            )
        }
    }

    @Test
    func mappingServiceStartWithoutConfirmationIsNeverBuilt() {
        #expect(throws: MapRosbridgeProtocolError.invalidCommand) {
            try MapRosbridgeProtocol.mappingServiceCommandFrame(
                command: .start,
                requestID: "ios-kartierung-3"
            )
        }
        #expect(throws: MapRosbridgeProtocolError.invalidCommand) {
            try MapRosbridgeProtocol.mappingServiceCommandFrame(
                command: .start,
                requestID: "ios-kartierung-3",
                confirmedStandingStill: false
            )
        }
    }

    @Test(arguments: [
        "",
        "ios kartierung",
        "ios.kartierung",
        "ios:kartierung",
        "ios-kartierung\n",
        "ios-kartierung-ä",
        "ios-kartierung/1",
        String(repeating: "a", count: 81)
    ])
    func mappingServiceRejectsInvalidRequestIDs(requestID: String) {
        #expect(throws: MapRosbridgeProtocolError.invalidCommand) {
            try MapRosbridgeProtocol.mappingServiceCommandFrame(
                command: .finish,
                requestID: requestID
            )
        }
    }

    @Test
    func mappingServiceAcceptsBoundaryRequestIDs() throws {
        let longest = String(repeating: "A", count: 80)
        let frame = try MapRosbridgeProtocol.mappingServiceCommandFrame(
            command: .abort,
            requestID: longest
        )
        #expect(try innerCommand(frame)["request_id"] as? String == longest)
        let appStyle = "ios-kartierung-\(UUID().uuidString.lowercased())"
        #expect(appStyle.count <= 80)
        _ = try MapRosbridgeProtocol.mappingServiceCommandFrame(
            command: .closeMap,
            requestID: appStyle
        )
        _ = try MapRosbridgeProtocol.mappingServiceCommandFrame(
            command: .finish,
            requestID: "_-9"
        )
    }

    @Test
    func decodesValidMappingServiceStatus() throws {
        let status = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(
                topic: "/kartierdienst/status_json",
                inner: mappingServiceInner()
            )
        ))
        #expect(status.version == 1)
        #expect(status.state == .mapping)
        #expect(status.text == "Bereit (ohne Antrieb – Amadeus fährt nicht). Danach „Fertig“.")
        #expect(status.driveEnabled == false)
        #expect(status.readyToDrive == true)
        #expect(status.allowed == [.finish, .abort])
        #expect(status.checks == ["Kreisel: bereit, Nullpunkt gemessen", "BEREIT (ohne Antrieb)"])
        #expect(status.mapVersion == nil)
        #expect(status.failure == nil)
        #expect(status.answer == MappingServiceAnswer(
            requestID: "ios-kartierung-1",
            ok: true,
            message: "Kartierung gestartet (ohne Antrieb)."
        ))
        #expect(status.running == MappingServiceRun(kind: .session, pid: 4242))
        #expect(status.time == "2026-12-05T12:00:00+00:00")
        #expect(status.notReadyCheckLine == nil)
    }

    @Test
    func decodesEveryKnownMappingServiceState() throws {
        for state in MappingServiceState.allCases {
            var inner = mappingServiceInner()
            inner["zustand"] = state.rawValue
            inner["erlaubt"] = []
            inner["antwort"] = NSNull()
            inner["laeuft"] = NSNull()
            let status = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
            ))
            #expect(status.state == state)
            #expect(status.answer == nil)
            #expect(status.running == nil)
        }
    }

    @Test
    func rejectsMappingServiceStatusWithWrongVersion() throws {
        for version in [0, 2] {
            var inner = mappingServiceInner()
            inner["version"] = version
            #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
                try MapRosbridgeProtocol.decodeMappingServiceStatus(
                    from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
                )
            }
        }
        var missing = mappingServiceInner()
        missing.removeValue(forKey: "version")
        #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
            try MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: missing)
            )
        }
    }

    @Test
    func rejectsMappingServiceStatusWithUnknownState() throws {
        var inner = mappingServiceInner()
        inner["zustand"] = "faehrt"
        #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
            try MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
            )
        }
    }

    @Test(arguments: ["fahren", "status", "Starten", ""])
    func rejectsMappingServiceStatusWithUnknownAllowedValue(value: String) throws {
        var inner = mappingServiceInner()
        inner["erlaubt"] = ["abbrechen", value]
        #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
            try MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
            )
        }
    }

    @Test
    func rejectsIncompleteMappingServiceStatus() throws {
        for key in ["zustand", "text", "antrieb", "bereit_zum_fahren", "erlaubt", "pruefung", "zeit"] {
            var inner = mappingServiceInner()
            inner.removeValue(forKey: key)
            #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
                try MapRosbridgeProtocol.decodeMappingServiceStatus(
                    from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
                )
            }
        }
        var blankText = mappingServiceInner()
        blankText["text"] = "   "
        #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
            try MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: blankText)
            )
        }
        var unknownRun = mappingServiceInner()
        unknownRun["laeuft"] = ["art": "fahrt", "pid": 1]
        #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
            try MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: unknownRun)
            )
        }
        let notJSON = """
        {"op":"publish","topic":"/kartierdienst/status_json","msg":{"data":"kein JSON"}}
        """
        #expect(throws: MapRosbridgeProtocolError.invalidMappingServiceStatus) {
            try MapRosbridgeProtocol.decodeMappingServiceStatus(from: notJSON)
        }
    }

    @Test
    func mappingServiceDecoderIgnoresForeignTopicsAndOps() throws {
        let foreign = try stringTopicFrame(
            topic: "/robot_map_manager/status_json",
            inner: mappingServiceInner()
        )
        #expect(try MapRosbridgeProtocol.decodeMappingServiceStatus(from: foreign) == nil)
        let other = """
        {"op":"publish","topic":"/other","msg":{"anything":true}}
        """
        #expect(try MapRosbridgeProtocol.decodeMappingServiceStatus(from: other) == nil)
        let statusOp = """
        {"op":"status","level":"warning","msg":"Kartierdienst"}
        """
        #expect(try MapRosbridgeProtocol.decodeMappingServiceStatus(from: statusOp) == nil)
        #expect(
            try MapRosbridgeProtocol.incomingTopic(
                from: try stringTopicFrame(
                    topic: "/kartierdienst/status_json",
                    inner: mappingServiceInner()
                )
            ) == MapRosbridgeProtocol.mappingServiceStatusTopic
        )
    }

    @Test
    func mappingServiceShowsLastCheckLineOnlyWhenNotReady() throws {
        var inner = mappingServiceInner()
        inner["zustand"] = "startet"
        inner["bereit_zum_fahren"] = false
        inner["pruefung"] = [
            "Kreisel: noch nicht bereit (bias)",
            "NICHT BEREIT: Kreisel noch nicht bereit (bias) – Amadeus nicht bewegen",
            "Nach 180 s noch nicht bereit; „Abbrechen“ oder am Jetson prüfen."
        ]
        let starting = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
        ))
        #expect(starting.notReadyCheckLine ==
            "Nach 180 s noch nicht bereit; „Abbrechen“ oder am Jetson prüfen.")

        inner["zustand"] = "kartiert"
        inner["pruefung"] = ["Laser /scan: 0.0 je Sekunde", "NICHT BEREIT: Laser /scan zu selten"]
        let mapping = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
        ))
        #expect(mapping.notReadyCheckLine == "NICHT BEREIT: Laser /scan zu selten")

        inner["zustand"] = "karte"
        let provided = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
        ))
        #expect(provided.notReadyCheckLine == nil)

        inner["zustand"] = "startet"
        inner["pruefung"] = []
        let empty = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
        ))
        #expect(empty.notReadyCheckLine == nil)
    }

    @Test
    func mappingServiceButtonsNeedFreshStatus() throws {
        let status = try mappingServiceStatus(allowed: [.start])
        let receivedAt = Date(timeIntervalSinceReferenceDate: 1_000)
        #expect(MappingServiceClientPolicy.statusFreshnessInterval == 6)
        #expect(MappingServiceClientPolicy.canSend(
            .start, status: status, receivedAt: receivedAt,
            now: receivedAt, requestIsPending: false
        ))
        #expect(MappingServiceClientPolicy.canSend(
            .start, status: status, receivedAt: receivedAt,
            now: receivedAt.addingTimeInterval(6), requestIsPending: false
        ))
        #expect(!MappingServiceClientPolicy.canSend(
            .start, status: status, receivedAt: receivedAt,
            now: receivedAt.addingTimeInterval(6.01), requestIsPending: false
        ))
        #expect(!MappingServiceClientPolicy.canSend(
            .start, status: status, receivedAt: nil,
            now: receivedAt, requestIsPending: false
        ))
        #expect(!MappingServiceClientPolicy.canSend(
            .start, status: nil, receivedAt: receivedAt,
            now: receivedAt, requestIsPending: false
        ))
        // Eine Uhr, die rückwärts springt, macht den Status nicht frisch.
        #expect(!MappingServiceClientPolicy.isStatusFresh(
            receivedAt: receivedAt, now: receivedAt.addingTimeInterval(-1)
        ))
    }

    @Test
    func mappingServiceButtonsFollowAllowedList() throws {
        let now = Date(timeIntervalSinceReferenceDate: 2_000)
        let mapping = try mappingServiceStatus(allowed: [.finish, .abort])
        #expect(!MappingServiceClientPolicy.canSend(
            .start, status: mapping, receivedAt: now, now: now, requestIsPending: false
        ))
        #expect(MappingServiceClientPolicy.canSend(
            .finish, status: mapping, receivedAt: now, now: now, requestIsPending: false
        ))
        #expect(MappingServiceClientPolicy.canSend(
            .abort, status: mapping, receivedAt: now, now: now, requestIsPending: false
        ))
        #expect(!MappingServiceClientPolicy.canSend(
            .closeMap, status: mapping, receivedAt: now, now: now, requestIsPending: false
        ))

        let nothing = try mappingServiceStatus(allowed: [])
        for command in MappingServiceCommand.allCases {
            #expect(!MappingServiceClientPolicy.canSend(
                command, status: nothing, receivedAt: now, now: now, requestIsPending: false
            ))
        }

        let all = try mappingServiceStatus(allowed: [.start, .finish, .abort, .closeMap])
        #expect(!MappingServiceClientPolicy.canSend(
            .status, status: all, receivedAt: now, now: now, requestIsPending: false
        ))
    }

    @Test
    func mappingServiceTimeoutsCoverTheServiceSteps() {
        // Der Dienst antwortet erst nach dem ganzen Schritt (START_WARTEN_S 60,
        // BEENDEN_WARTEN_S 30, Werkzeug bis 60 s); 12 s wären im Normalbetrieb zu kurz.
        #expect(MappingServiceClientPolicy.responseTimeoutSeconds(for: .start) >= 90)
        #expect(MappingServiceClientPolicy.responseTimeoutSeconds(for: .finish) >= 150)
        #expect(MappingServiceClientPolicy.responseTimeoutSeconds(for: .abort) >= 30)
        #expect(MappingServiceClientPolicy.responseTimeoutSeconds(for: .closeMap) >= 30)
    }

    @Test
    func manualMapSaveIsBlockedWhileMappingServiceIsBusy() throws {
        #expect(!MappingServiceClientPolicy.blocksManualMapSave(status: nil))
        var inner = mappingServiceInner()
        for state in MappingServiceState.allCases {
            inner["zustand"] = state.rawValue
            let status = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
                from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
            ))
            let busy = [MappingServiceState.starting, .mapping, .saving, .stopping, .providingMap]
                .contains(state)
            #expect(MappingServiceClientPolicy.blocksManualMapSave(status: status) == busy)
        }
    }

    @Test
    func mappingServiceButtonsStayLockedWhileOwnRequestIsPending() throws {
        let now = Date(timeIntervalSinceReferenceDate: 3_000)
        let all = try mappingServiceStatus(allowed: [.start, .finish, .abort, .closeMap])
        for command in MappingServiceCommand.offerable {
            #expect(MappingServiceClientPolicy.canSend(
                command, status: all, receivedAt: now, now: now, requestIsPending: false
            ))
            #expect(!MappingServiceClientPolicy.canSend(
                command, status: all, receivedAt: now, now: now, requestIsPending: true
            ))
        }
    }

    @Test
    func mappingServiceAnswerBelongsOnlyToOwnRequest() throws {
        let status = try mappingServiceStatus(allowed: [.finish, .abort])
        #expect(MappingServiceClientPolicy.answer(for: "ios-kartierung-1", in: status)?.ok == true)
        #expect(MappingServiceClientPolicy.answer(for: "ios-kartierung-2", in: status) == nil)
        #expect(MappingServiceClientPolicy.answer(for: nil, in: status) == nil)

        var inner = mappingServiceInner()
        inner["antwort"] = ["request_id": NSNull(), "ok": false, "message": "Befehl ist kein JSON-Objekt."]
        let anonymous = try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
        ))
        #expect(anonymous.answer?.requestID == nil)
        #expect(MappingServiceClientPolicy.answer(for: "ios-kartierung-1", in: anonymous) == nil)
    }

    @Test
    func decodesMapManagerAndSemanticStatusBoundToSameFingerprint() throws {
        let fingerprint = String(repeating: "a", count: 64)
        let mapManagerInner: [String: Any] = [
            "schema_version": 1,
            "event": "save_result",
            "ok": true,
            "request_id": "ios-map-1",
            "message": "Karte gespeichert",
            "map": [
                "snapshot_available": true,
                "summary": mapReference(fingerprint: fingerprint)
            ],
            "storage": [
                "last_saved": [
                    "name": "wohnung",
                    "version": "20260814T070000123456Z-aaaaaaaaaaaa",
                    "width": 48,
                    "height": 36,
                    "resolution": 0.1,
                    "frame_id": "map",
                    "fingerprint": fingerprint
                ]
            ]
        ]
        let manager = try #require(MapRosbridgeProtocol.decodeMapManagerStatus(
            from: try stringTopicFrame(
                topic: "/robot_map_manager/status_json",
                inner: mapManagerInner
            )
        ))
        #expect(manager.event == "save_result")
        #expect(manager.storage.lastSaved?.name == "wohnung")
        #expect(manager.map.summary?.fingerprint == fingerprint)

        let semanticInner: [String: Any] = [
            "schema_version": 1,
            "event": "snapshot",
            "ok": true,
            "request_id": NSNull(),
            "message": "Semantische Karte bereit",
            "semantic_map": [
                "map_ref": mapReference(
                    fingerprint: fingerprint,
                    name: "wohnung",
                    version: "20260814T070000123456Z-aaaaaaaaaaaa"
                ),
                "revision": 4,
                "editable": true,
                "rooms": [roomObject()]
            ]
        ]
        let semantic = try #require(MapRosbridgeProtocol.decodeSemanticMapStatus(
            from: try stringTopicFrame(
                topic: "/semantic_map/status_json",
                inner: semanticInner
            )
        ))
        #expect(semantic.semanticMap?.revision == 4)
        #expect(semantic.semanticMap?.rooms.first?.name == "Wohnzimmer")
        #expect(semantic.semanticMap?.mapRef?.fingerprint == fingerprint)
    }

    @Test
    func semanticCommandsHaveExactInnerContract() throws {
        let fingerprint = String(repeating: "b", count: 64)
        let room = try SemanticRoom(
            id: "room-1",
            name: "Wohnzimmer",
            color: "#4FC3F7",
            polygon: [
                MapPoint(x: 0, y: 0),
                MapPoint(x: 2, y: 0),
                MapPoint(x: 2, y: 2),
                MapPoint(x: 0, y: 2)
            ],
            navigationGoal: SemanticNavigationGoal(x: 1, y: 1, yaw: 0)
        )

        let upsertFrame = try MapRosbridgeProtocol.upsertRoomFrame(
            room: room,
            mapFingerprint: fingerprint,
            baseRevision: 7,
            requestID: "ios-room-1"
        )
        #expect(try jsonObject(upsertFrame)["topic"] as? String == "/semantic_map/command_json")
        let upsert = try innerCommand(upsertFrame)
        #expect(Set(upsert.keys) == [
            "command", "request_id", "map_fingerprint", "base_revision", "room"
        ])
        #expect(upsert["command"] as? String == "upsert_room")
        #expect(upsert["base_revision"] as? Int == 7)
        #expect((upsert["room"] as? [String: Any])?["navigation_goal"] != nil)

        let deleteFrame = try MapRosbridgeProtocol.deleteRoomFrame(
            roomID: "room-1",
            mapFingerprint: fingerprint,
            baseRevision: 8,
            requestID: "ios-room-2"
        )
        #expect(try jsonObject(deleteFrame)["topic"] as? String == "/semantic_map/command_json")
        let delete = try innerCommand(deleteFrame)
        #expect(Set(delete.keys) == [
            "command", "request_id", "map_fingerprint", "base_revision", "room_id"
        ])
        #expect(delete["command"] as? String == "delete_room")
        #expect(delete["room_id"] as? String == "room-1")

        let saveFrame = try MapRosbridgeProtocol.saveMapFrame(
            name: "wohnung",
            requestID: "ios-map-1"
        )
        #expect(
            try jsonObject(saveFrame)["topic"] as? String ==
                "/robot_map_manager/command_json"
        )
        let save = try innerCommand(saveFrame)
        #expect(Set(save.keys) == ["command", "name", "request_id"])
        #expect(save["command"] as? String == "save")
        #expect(save["name"] as? String == "wohnung")
    }

    @Test(arguments: [
        "Room-1",
        "room.1",
        "raum 1",
        " room-1",
        "room-1 ",
        "_raum",
        "-raum",
        String(repeating: "r", count: 65)
    ])
    func rejectsDeleteCommandsWithBackendInvalidRoomID(roomID: String) {
        #expect(throws: MapRosbridgeProtocolError.invalidCommand) {
            try MapRosbridgeProtocol.deleteRoomFrame(
                roomID: roomID,
                mapFingerprint: String(repeating: "b", count: 64),
                baseRevision: 1,
                requestID: "ios-room-delete-invalid"
            )
        }
    }

    @Test
    func acceptsFailClosedSemanticStatusBeforeFirstMapSave() throws {
        let inner: [String: Any] = [
            "schema_version": 1,
            "event": "status",
            "ok": false,
            "request_id": NSNull(),
            "message": "Zuerst Karte speichern",
            "semantic_map": [
                "map_ref": NSNull(),
                "revision": NSNull(),
                "rooms": [],
                "editable": false,
                "edit_block_reason": "Keine gespeicherte Version"
            ]
        ]
        let status = try #require(MapRosbridgeProtocol.decodeSemanticMapStatus(
            from: try stringTopicFrame(topic: "/semantic_map/status_json", inner: inner)
        ))
        #expect(status.semanticMap?.mapRef == nil)
        #expect(status.semanticMap?.revision == nil)
        #expect(status.semanticMap?.rooms.isEmpty == true)
        #expect(status.semanticMap?.editable == false)
    }

    @Test
    func rejectsSemanticStatusWithoutRequiredSnapshotObject() throws {
        let inner: [String: Any] = [
            "schema_version": 1,
            "event": "status",
            "ok": false,
            "request_id": NSNull(),
            "message": "Semantischer Status fehlt",
            "semantic_map": NSNull()
        ]
        #expect(throws: MapRosbridgeProtocolError.invalidSemanticMapStatus) {
            try MapRosbridgeProtocol.decodeSemanticMapStatus(
                from: try stringTopicFrame(topic: "/semantic_map/status_json", inner: inner)
            )
        }
    }

    @Test
    func semanticClientPolicySeparatesFirstSaveFromRestartResume() throws {
        let map = try policyMap()
        let managerWithoutLastSaved = policyManager(for: map, hasLastSaved: false)
        let unbound = SemanticMapStatusEnvelope(
            schemaVersion: 1,
            event: "status",
            ok: false,
            requestID: nil,
            message: "Zuerst Karte speichern",
            semanticMap: SemanticMapSnapshot(
                mapRef: nil,
                revision: nil,
                rooms: [],
                editable: false
            )
        )
        #expect(SemanticMapClientPolicy.canOfferInitialMapSave(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: unbound,
            saveIsPending: false,
            previousSaveResultIsUnknown: false
        ))
        #expect(!SemanticMapClientPolicy.canOfferInitialMapSave(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: nil,
            saveIsPending: false,
            previousSaveResultIsUnknown: false
        ))
        #expect(!SemanticMapClientPolicy.canOfferInitialMapSave(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: unbound,
            saveIsPending: false,
            previousSaveResultIsUnknown: true
        ))

        let matchingButLocked = policySemanticStatus(
            for: map,
            revision: 3,
            editable: false,
            rooms: []
        )
        #expect(!SemanticMapClientPolicy.canOfferInitialMapSave(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: matchingButLocked,
            saveIsPending: false,
            previousSaveResultIsUnknown: false
        ))
        #expect(!SemanticMapClientPolicy.canEditRooms(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: matchingButLocked,
            mutationIsPending: false,
            reloadIsRequired: false
        ))

        // Nach Backend-Neustart kann last_saved fehlen. Eine passende,
        // freigegebene persistierte Semantik bleibt dennoch bearbeitbar.
        let resumed = policySemanticStatus(
            for: map,
            revision: 3,
            editable: true,
            rooms: []
        )
        #expect(SemanticMapClientPolicy.canEditRooms(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: resumed,
            mutationIsPending: false,
            reloadIsRequired: false
        ))
        #expect(!SemanticMapClientPolicy.canEditRooms(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: resumed,
            mutationIsPending: true,
            reloadIsRequired: false
        ))
        #expect(!SemanticMapClientPolicy.canEditRooms(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: resumed,
            mutationIsPending: false,
            reloadIsRequired: true
        ))
        #expect(SemanticMapClientPolicy.matchedSnapshot(
            mapIsLive: true,
            currentMap: map,
            managerStatus: managerWithoutLastSaved,
            semanticStatus: resumed
        )?.revision == 3)
    }

    @Test
    func semanticClientPolicyRejectsCurrentMapManagerError() throws {
        let map = try policyMap()
        let failedManager = policyManager(
            for: map,
            hasLastSaved: false,
            ok: false
        )
        let unbound = SemanticMapStatusEnvelope(
            schemaVersion: 1,
            event: "status",
            ok: false,
            requestID: nil,
            message: "Zuerst Karte speichern",
            semanticMap: SemanticMapSnapshot(
                mapRef: nil,
                revision: nil,
                rooms: [],
                editable: false
            )
        )
        let editable = policySemanticStatus(
            for: map,
            revision: 1,
            editable: true,
            rooms: []
        )
        #expect(!SemanticMapClientPolicy.canOfferInitialMapSave(
            mapIsLive: true,
            currentMap: map,
            managerStatus: failedManager,
            semanticStatus: unbound,
            saveIsPending: false,
            previousSaveResultIsUnknown: false
        ))
        #expect(!SemanticMapClientPolicy.canEditRooms(
            mapIsLive: true,
            currentMap: map,
            managerStatus: failedManager,
            semanticStatus: editable,
            mutationIsPending: false,
            reloadIsRequired: false
        ))
        #expect(SemanticMapClientPolicy.matchedSnapshot(
            mapIsLive: true,
            currentMap: map,
            managerStatus: failedManager,
            semanticStatus: editable
        ) == nil)
    }

    @Test
    func semanticClientPolicyRejectsAmbiguousMutationAcknowledgements() throws {
        let map = try policyMap()
        let manager = policyManager(for: map, hasLastSaved: false)
        let room = try policyRoom()
        let requestID = "ios-room-policy"

        let accepted = policySemanticStatus(
            for: map,
            revision: 4,
            editable: true,
            rooms: [room],
            requestID: requestID
        )
        #expect(SemanticMapClientPolicy.validateMutationAcknowledgement(
            accepted,
            expectedRequestID: requestID,
            mapIsLive: true,
            currentMap: map,
            managerStatus: manager,
            expectedFingerprint: map.contentFingerprint,
            baseRevision: 3,
            expectation: .upsert(roomID: room.id)
        ) == .accepted)

        let sameRevision = policySemanticStatus(
            for: map,
            revision: 3,
            editable: true,
            rooms: [room],
            requestID: requestID
        )
        #expect(SemanticMapClientPolicy.validateMutationAcknowledgement(
            sameRevision,
            expectedRequestID: requestID,
            mapIsLive: true,
            currentMap: map,
            managerStatus: manager,
            expectedFingerprint: map.contentFingerprint,
            baseRevision: 3,
            expectation: .upsert(roomID: room.id)
        ) == .revisionDidNotAdvance)

        let foreignMap = policySemanticStatus(
            for: map,
            fingerprint: String(repeating: "c", count: 64),
            revision: 4,
            editable: true,
            rooms: [room],
            requestID: requestID
        )
        #expect(SemanticMapClientPolicy.validateMutationAcknowledgement(
            foreignMap,
            expectedRequestID: requestID,
            mapIsLive: true,
            currentMap: map,
            managerStatus: manager,
            expectedFingerprint: map.contentFingerprint,
            baseRevision: 3,
            expectation: .upsert(roomID: room.id)
        ) == .invalidBinding)

        let missingRoom = policySemanticStatus(
            for: map,
            revision: 4,
            editable: true,
            rooms: [],
            requestID: requestID
        )
        #expect(SemanticMapClientPolicy.validateMutationAcknowledgement(
            missingRoom,
            expectedRequestID: requestID,
            mapIsLive: true,
            currentMap: map,
            managerStatus: manager,
            expectedFingerprint: map.contentFingerprint,
            baseRevision: 3,
            expectation: .upsert(roomID: room.id)
        ) == .expectedRoomMissing)
        #expect(SemanticMapClientPolicy.validateMutationAcknowledgement(
            accepted,
            expectedRequestID: requestID,
            mapIsLive: true,
            currentMap: map,
            managerStatus: manager,
            expectedFingerprint: map.contentFingerprint,
            baseRevision: 3,
            expectation: .delete(roomID: room.id)
        ) == .deletedRoomStillPresent)
    }

    @Test
    func boundaryOnlyRoomOmitsNavigationGoalOnTheWire() throws {
        let room = try SemanticRoom(
            id: "room-boundary-only",
            name: "Abstellraum",
            color: "#4FC3F7",
            polygon: [
                MapPoint(x: 1, y: 1),
                MapPoint(x: 5, y: 1),
                MapPoint(x: 5, y: 5),
                MapPoint(x: 1, y: 5)
            ]
        )
        let encoded = try JSONEncoder().encode(room)
        let object = try #require(
            try JSONSerialization.jsonObject(with: encoded) as? [String: Any]
        )
        #expect(object["navigation_goal"] == nil)
        #expect(try JSONDecoder().decode(SemanticRoom.self, from: encoded).navigationGoal == nil)

        let frame = try MapRosbridgeProtocol.upsertRoomFrame(
            room: room,
            mapFingerprint: String(repeating: "b", count: 64),
            baseRevision: 0,
            requestID: "ios-room-boundary-only"
        )
        let command = try innerCommand(frame)
        let roomPayload = try #require(command["room"] as? [String: Any])
        #expect(roomPayload["navigation_goal"] == nil)

        let map = try policyMap()
        let status = policySemanticStatus(
            for: map,
            revision: 1,
            editable: true,
            rooms: [room]
        )
        #expect(status.semanticMap?.isValid == true)
    }

    @Test
    func boundedTimeoutResolutionNeverRequestsAnAutomaticRetry() {
        #expect(SemanticMapClientPolicy.responseTimeoutNanoseconds == 12_000_000_000)
        #expect(SemanticMapClientPolicy.timeoutResolution(
            pendingRequestID: "ios-room-1",
            firedRequestID: "ios-room-1"
        ) == .statusUnknownNoRetry)
        #expect(SemanticMapClientPolicy.timeoutResolution(
            pendingRequestID: "ios-room-new",
            firedRequestID: "ios-room-old"
        ) == .ignore)
    }

    @Test
    func semanticSnapshotEnforcesBackendLimitOf256Rooms() throws {
        let map = try policyMap()
        let reference = try #require(policySemanticStatus(
            for: map,
            revision: 0,
            editable: true,
            rooms: []
        ).semanticMap?.mapRef)
        let rooms = try (0..<257).map { index in
            try SemanticRoom(
                id: "room-\(index)",
                name: "Testraum \(index)",
                color: nil,
                polygon: [
                    MapPoint(x: 1, y: 1),
                    MapPoint(x: 5, y: 1),
                    MapPoint(x: 5, y: 5),
                    MapPoint(x: 1, y: 5)
                ],
                navigationGoal: SemanticNavigationGoal(x: 3, y: 3, yaw: 0)
            )
        }
        #expect(SemanticMapSnapshot(
            mapRef: reference,
            revision: 1,
            rooms: Array(rooms.prefix(256)),
            editable: true
        ).isValid)
        #expect(!SemanticMapSnapshot(
            mapRef: reference,
            revision: 1,
            rooms: rooms,
            editable: true
        ).isValid)
    }

    @Test
    func semanticPolygonComplexityMatchesBackendLimits() throws {
        let tooManyPoints = (0..<65).map { index in
            let angle = 2 * Double.pi * Double(index) / 65
            return MapPoint(x: 3 + cos(angle), y: 3 + sin(angle))
        }
        do {
            _ = try SemanticRoom(
                id: "room-too-complex",
                name: "Zu komplex",
                color: nil,
                polygon: tooManyPoints,
                navigationGoal: SemanticNavigationGoal(x: 3, y: 3, yaw: 0)
            )
            Issue.record("65 Polygonpunkte hätten abgelehnt werden müssen")
        } catch let error as SemanticMapValidationError {
            #expect(error == .invalidPolygon)
        }

        let map = try policyMap()
        let reference = try #require(policySemanticStatus(
            for: map,
            revision: 0,
            editable: true,
            rooms: []
        ).semanticMap?.mapRef)
        let polygon = (0..<17).map { index in
            let angle = 2 * Double.pi * Double(index) / 17
            return MapPoint(x: 3 + cos(angle), y: 3 + sin(angle))
        }
        let rooms = try (0..<242).map { index in
            try SemanticRoom(
                id: "room-complex-\(index)",
                name: "Komplex \(index)",
                color: nil,
                polygon: polygon,
                navigationGoal: SemanticNavigationGoal(x: 3, y: 3, yaw: 0)
            )
        }
        #expect(!SemanticMapSnapshot(
            mapRef: reference,
            revision: 1,
            rooms: rooms,
            editable: true
        ).isValid)
    }

    @Test
    func rejectsSemanticRoomWhoseGoalIsOutsidePolygon() throws {
        do {
            _ = try SemanticRoom(
                id: "room-1",
                name: "Flur",
                color: nil,
                polygon: [
                    MapPoint(x: 0, y: 0),
                    MapPoint(x: 1, y: 0),
                    MapPoint(x: 1, y: 1)
                ],
                navigationGoal: SemanticNavigationGoal(x: 5, y: 5, yaw: 0)
            )
            Issue.record("Ein Ziel außerhalb des Raums hätte abgelehnt werden müssen")
        } catch let error as SemanticMapValidationError {
            #expect(error == .navigationGoalOutsideRoom)
        }
    }

    @Test(arguments: ["Wohn\nzimmer", "Kueche\tNord", "Flur\u{7F}West"])
    func rejectsRoomNamesWithBackendForbiddenControlCharacters(name: String) {
        #expect(throws: SemanticMapValidationError.invalidRoomName) {
            try SemanticRoom(
                id: "room-1",
                name: name,
                color: nil,
                polygon: [
                    MapPoint(x: 0, y: 0),
                    MapPoint(x: 2, y: 0),
                    MapPoint(x: 1, y: 2)
                ],
                navigationGoal: SemanticNavigationGoal(x: 1, y: 1, yaw: 0)
            )
        }
        let oversizedCodePointName = "W" + String(repeating: "\u{0301}", count: 81)
        #expect(throws: SemanticMapValidationError.invalidRoomName) {
            try SemanticRoom(
                id: "room-1",
                name: oversizedCodePointName,
                color: nil,
                polygon: [
                    MapPoint(x: 0, y: 0),
                    MapPoint(x: 2, y: 0),
                    MapPoint(x: 1, y: 2)
                ],
                navigationGoal: SemanticNavigationGoal(x: 1, y: 1, yaw: 0)
            )
        }
    }

    @Test
    func rejectsSelfIntersectingRoomPolygon() {
        let bowTie = [
            MapPoint(x: 0, y: 0),
            MapPoint(x: 2, y: 2),
            MapPoint(x: 0, y: 2),
            MapPoint(x: 2, y: 0)
        ]
        #expect(!SemanticGeometry.isSimplePolygon(bowTie))
        #expect(!SemanticGeometry.isSimplePolygon([
            MapPoint(x: 0, y: 0),
            MapPoint(x: 0.001, y: 0),
            MapPoint(x: 0, y: 0.001)
        ]))
    }

    @Test
    func viewportTransformHandlesYawMirrorAspectFitZoomAndPan() throws {
        let halfSqrt = sqrt(0.5)
        let map = try RobotMapSnapshot(
            width: 100,
            height: 50,
            resolution: 0.1,
            origin: RobotMapOrigin(
                positionX: 1,
                positionY: 2,
                positionZ: 0,
                orientationX: 0,
                orientationY: 0,
                orientationZ: halfSqrt,
                orientationW: halfSqrt
            ),
            frameID: "map",
            cells: [Int](repeating: 0, count: 5_000)
        )
        let transform = RobotMapViewportTransform(
            map: map,
            viewportWidth: 300,
            viewportHeight: 300,
            scale: 2,
            offsetX: 10,
            offsetY: -20
        )

        // Lokaler Kartenpunkt (2, 1) wird durch origin-yaw=90° zu (0, 4).
        let worldPoint = MapPoint(x: 0, y: 4)
        let screen = transform.screenPoint(for: worldPoint)
        #expect(abs(screen.x - (-20)) < 0.000_001)
        #expect(abs(screen.y - 220) < 0.000_001)
        let roundTrip = try #require(transform.mapPoint(forScreenPoint: screen))
        #expect(abs(roundTrip.x - worldPoint.x) < 0.000_001)
        #expect(abs(roundTrip.y - worldPoint.y) < 0.000_001)

        let bottomLocalWorld = MapPoint(x: 1, y: 2)
        let bottom = transform.screenPoint(for: bottomLocalWorld)
        let topLocalWorld = MapPoint(x: -4, y: 2)
        let top = transform.screenPoint(for: topLocalWorld)
        #expect(bottom.y > top.y) // OccupancyGrid-Y wird im Bild gespiegelt.
    }

    @Test
    func viewportTransformRoundTripsGestureRotation() throws {
        let map = try policyMap()
        let rotated = RobotMapViewportTransform(
            map: map,
            viewportWidth: 400,
            viewportHeight: 300,
            scale: 1.8,
            offsetX: 12,
            offsetY: -8,
            rotationRadians: .pi / 3
        )
        let unrotated = RobotMapViewportTransform(
            map: map,
            viewportWidth: 400,
            viewportHeight: 300,
            scale: 1.8,
            offsetX: 12,
            offsetY: -8
        )
        let worldPoint = MapPoint(x: 4, y: 7)
        let rotatedScreen = rotated.screenPoint(for: worldPoint)
        let unrotatedScreen = unrotated.screenPoint(for: worldPoint)

        #expect(
            abs(rotatedScreen.x - unrotatedScreen.x) > 0.001 ||
                abs(rotatedScreen.y - unrotatedScreen.y) > 0.001
        )
        let roundTrip = try #require(rotated.mapPoint(forScreenPoint: rotatedScreen))
        #expect(abs(roundTrip.x - worldPoint.x) < 0.000_001)
        #expect(abs(roundTrip.y - worldPoint.y) < 0.000_001)

        let invalidRotation = RobotMapViewportTransform(
            map: map,
            viewportWidth: 400,
            viewportHeight: 300,
            scale: 1,
            offsetX: 0,
            offsetY: 0,
            rotationRadians: .infinity
        )
        #expect(invalidRotation.mapPoint(forScreenPoint: rotatedScreen) == nil)
    }

    @Test
    func rgbaRenderingMirrorsRowsVertically() throws {
        let frame = try mapFrame(
            width: 2,
            height: 2,
            cells: [
                -1, 0,   // untere OccupancyGrid-Zeile
                50, 100  // obere OccupancyGrid-Zeile
            ]
        )
        let decoded = try MapRosbridgeProtocol.decodeMap(from: frame)
        let map = try #require(decoded)

        #expect(map.rgbaPixels() == [
            128, 128, 128, 255, // 50 %, obere Bildzeile
            0, 0, 0, 255,       // belegt
            127, 127, 127, 255, // unbekannt, untere Bildzeile
            255, 255, 255, 255  // frei
        ])
    }

    @Test
    func rejectsWrongDataLength() throws {
        let frame = try mapFrame(width: 3, height: 2, cells: [0, 0, 0])

        do {
            _ = try MapRosbridgeProtocol.decodeMap(from: frame)
            Issue.record("Eine Karte mit falscher Datenlänge hätte abgelehnt werden müssen")
        } catch let error as RobotMapValidationError {
            #expect(error == .invalidDataLength(expected: 6, actual: 3))
            #expect(error.localizedDescription.contains("erwartet 6 Zellwerte"))
        }
    }

    @Test
    func rejectsFrameIDsAboveBackendCodePointLimitBeforeFingerprintEncoding() {
        // Swift zaehlt die gesamte Kombination sonst als ein Character. Der
        // Backendvertrag und der UInt16-Fingerprintcodec muessen dennoch vor
        // der Konvertierung begrenzen.
        let oversizedFrameID = "m" + String(repeating: "\u{0301}", count: 65_536)
        #expect(throws: RobotMapValidationError.invalidFrameID) {
            try RobotMapSnapshot(
                width: 1,
                height: 1,
                resolution: 0.05,
                origin: RobotMapOrigin(
                    positionX: 0,
                    positionY: 0,
                    positionZ: 0,
                    orientationX: 0,
                    orientationY: 0,
                    orientationZ: 0,
                    orientationW: 1
                ),
                frameID: oversizedFrameID,
                cells: [0]
            )
        }
    }

    @Test
    func rejectsInvalidResolution() throws {
        let frame = try mapFrame(
            width: 1,
            height: 1,
            resolution: 0,
            cells: [0]
        )

        do {
            _ = try MapRosbridgeProtocol.decodeMap(from: frame)
            Issue.record("Eine Karte ohne positive Auflösung hätte abgelehnt werden müssen")
        } catch let error as RobotMapValidationError {
            #expect(error == .invalidResolution(0))
            #expect(error.localizedDescription.contains("Kartenauflösung"))
        }
    }

    @Test
    func rejectsMapsAboveCellLimitBeforeCheckingPayloadLength() throws {
        let frame = try mapFrame(
            width: 2_001,
            height: 2_000,
            cells: []
        )

        do {
            _ = try MapRosbridgeProtocol.decodeMap(from: frame)
            Issue.record("Eine Karte oberhalb des Größenlimits hätte abgelehnt werden müssen")
        } catch let error as RobotMapValidationError {
            #expect(
                error == .cellLimitExceeded(
                    actual: 4_002_000,
                    maximum: RobotMapSnapshot.maximumCellCount
                )
            )
        }
    }

    @Test
    func rejectsCellCountOverflow() throws {
        do {
            _ = try RobotMapSnapshot(
                width: Int.max,
                height: 2,
                resolution: 0.05,
                origin: validOrigin,
                frameID: "map",
                cells: []
            )
            Issue.record("Überlaufende Kartenabmessungen hätten abgelehnt werden müssen")
        } catch let error as RobotMapValidationError {
            #expect(error == .cellCountOverflow(width: Int.max, height: 2))
        }
    }

    @Test(arguments: [-2, 101])
    func rejectsOccupancyValuesOutsideRosRange(value: Int) throws {
        let frame = try mapFrame(width: 1, height: 1, cells: [value])

        do {
            _ = try MapRosbridgeProtocol.decodeMap(from: frame)
            Issue.record("Der ungültige Kartenwert \(value) hätte abgelehnt werden müssen")
        } catch let error as RobotMapValidationError {
            #expect(error == .invalidOccupancyValue(index: 0, value: value))
            #expect(error.localizedDescription.contains("-1 und 100"))
        }
    }

    @Test
    func rejectsOriginWithZeroQuaternion() throws {
        let frame = try mapFrame(
            width: 1,
            height: 1,
            cells: [0],
            orientationW: 0
        )

        do {
            _ = try MapRosbridgeProtocol.decodeMap(from: frame)
            Issue.record("Ein Kartenursprung ohne gültige Orientierung hätte abgelehnt werden müssen")
        } catch let error as RobotMapValidationError {
            #expect(error == .invalidOrigin)
        }

        let nonNormalized = try mapFrame(
            width: 1,
            height: 1,
            cells: [0],
            orientationW: 2
        )
        #expect(throws: RobotMapValidationError.invalidOrigin) {
            try MapRosbridgeProtocol.decodeMap(from: nonNormalized)
        }
    }

    @Test
    func ignoresUnrelatedRosbridgePublish() throws {
        let frame = """
        {"op":"publish","topic":"/other","msg":{"anything":true}}
        """
        #expect(try MapRosbridgeProtocol.decodeMap(from: frame) == nil)
    }

    @Test
    func offlineMapSnapshotStoreRoundTripsValidatedMap() throws {
        let directory = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString, isDirectory: true)
        let fileURL = directory.appendingPathComponent("last-robot-map.plist")
        defer { try? FileManager.default.removeItem(at: directory) }

        let stored = CachedRobotMapSnapshot(
            map: try policyMap(),
            savedAt: Date(timeIntervalSinceReferenceDate: 123_456)
        )
        let store = RobotMapSnapshotStore(fileURL: fileURL)

        try store.save(stored)
        let loaded = try #require(store.load())

        #expect(loaded == stored)
    }

    private var validOrigin: RobotMapOrigin {
        RobotMapOrigin(
            positionX: -1.25,
            positionY: 2.5,
            positionZ: 0,
            orientationX: 0,
            orientationY: 0,
            orientationZ: 0,
            orientationW: 1
        )
    }

    private func mapFrame(
        width: Int,
        height: Int,
        resolution: Double = 0.05,
        frameID: String = "map",
        cells: [Int],
        orientationW: Double = 1
    ) throws -> String {
        let object: [String: Any] = [
            "op": "publish",
            "topic": "/map",
            "msg": [
                "header": [
                    "stamp": ["sec": 123, "nanosec": 456],
                    "frame_id": frameID
                ],
                "info": [
                    "map_load_time": ["sec": 100, "nanosec": 0],
                    "resolution": resolution,
                    "width": width,
                    "height": height,
                    "origin": [
                        "position": ["x": -1.25, "y": 2.5, "z": 0],
                        "orientation": ["x": 0, "y": 0, "z": 0, "w": orientationW]
                    ]
                ],
                "data": cells
            ]
        ]
        let data = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys])
        return try #require(String(data: data, encoding: .utf8))
    }

    private func jsonObject(_ text: String) throws -> [String: Any] {
        let data = try #require(text.data(using: .utf8))
        return try #require(
            JSONSerialization.jsonObject(with: data) as? [String: Any]
        )
    }

    private func innerCommand(_ frame: String) throws -> [String: Any] {
        try jsonObject(innerCommandText(frame))
    }

    private func innerCommandText(_ frame: String) throws -> String {
        let outer = try jsonObject(frame)
        let message = try #require(outer["msg"] as? [String: Any])
        return try #require(message["data"] as? String)
    }

    /// Ein Status, wie ihn der Kartierdienst (kartierdienst.py) sendet.
    private func mappingServiceInner() -> [String: Any] {
        [
            "version": 1,
            "zustand": "kartiert",
            "text": "Bereit (ohne Antrieb – Amadeus fährt nicht). Danach „Fertig“.",
            "antrieb": false,
            "bereit_zum_fahren": true,
            "erlaubt": ["fertig", "abbrechen"],
            "pruefung": ["Kreisel: bereit, Nullpunkt gemessen", "BEREIT (ohne Antrieb)"],
            "fassung": NSNull(),
            "fehler": NSNull(),
            "antwort": [
                "request_id": "ios-kartierung-1",
                "ok": true,
                "message": "Kartierung gestartet (ohne Antrieb)."
            ],
            "laeuft": ["art": "sitzung", "pid": 4242],
            "zeit": "2026-12-05T12:00:00+00:00"
        ]
    }

    private func mappingServiceStatus(
        allowed: [MappingServiceCommand]
    ) throws -> MappingServiceStatus {
        var inner = mappingServiceInner()
        inner["erlaubt"] = allowed.map(\.rawValue)
        return try #require(MapRosbridgeProtocol.decodeMappingServiceStatus(
            from: try stringTopicFrame(topic: "/kartierdienst/status_json", inner: inner)
        ))
    }

    private func stringTopicFrame(
        topic: String,
        inner: [String: Any]
    ) throws -> String {
        let innerData = try JSONSerialization.data(withJSONObject: inner, options: [.sortedKeys])
        let innerText = try #require(String(data: innerData, encoding: .utf8))
        let outer: [String: Any] = [
            "op": "publish",
            "topic": topic,
            "msg": ["data": innerText]
        ]
        let outerData = try JSONSerialization.data(withJSONObject: outer, options: [.sortedKeys])
        return try #require(String(data: outerData, encoding: .utf8))
    }

    private func mapReference(
        fingerprint: String,
        name: String? = nil,
        version: String? = nil
    ) -> [String: Any] {
        var value: [String: Any] = [
            "width": 48,
            "height": 36,
            "resolution": 0.1,
            "frame_id": "map",
            "fingerprint": fingerprint,
            "origin": [
                "position": ["x": -2.4, "y": -1.8, "z": 0.0],
                "orientation": ["x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0]
            ]
        ]
        if let name { value["name"] = name }
        if let version { value["version"] = version }
        return value
    }

    private func roomObject() -> [String: Any] {
        [
            "id": "room-wohnzimmer",
            "name": "Wohnzimmer",
            "color": "#4FC3F7",
            "polygon": [
                ["x": -2.0, "y": -1.0],
                ["x": -0.2, "y": -1.0],
                ["x": -0.2, "y": 0.8],
                ["x": -2.0, "y": 0.8]
            ],
            "navigation_goal": ["x": -1.0, "y": 0.0, "yaw": 0.0]
        ]
    }

    private func policyMap() throws -> RobotMapSnapshot {
        try RobotMapSnapshot(
            width: 10,
            height: 10,
            resolution: 1,
            origin: RobotMapOrigin(
                positionX: 0,
                positionY: 0,
                positionZ: 0,
                orientationX: 0,
                orientationY: 0,
                orientationZ: 0,
                orientationW: 1
            ),
            frameID: "map",
            cells: [Int](repeating: 0, count: 100)
        )
    }

    private func policyManager(
        for map: RobotMapSnapshot,
        hasLastSaved: Bool,
        ok: Bool = true
    ) -> RobotMapManagerStatusEnvelope {
        let saved = hasLastSaved ? RobotMapManagerStatusEnvelope.SavedMap(
            name: "wohnung",
            version: "20260814T070000123456Z-\(map.contentFingerprint.prefix(12))",
            width: map.width,
            height: map.height,
            resolution: map.resolution,
            frameID: map.frameID,
            fingerprint: map.contentFingerprint
        ) : nil
        return RobotMapManagerStatusEnvelope(
            schemaVersion: 1,
            event: "status",
            ok: ok,
            requestID: nil,
            message: "Kartenmanager bereit",
            map: .init(
                snapshotAvailable: true,
                summary: .init(
                    width: map.width,
                    height: map.height,
                    resolution: map.resolution,
                    frameID: map.frameID,
                    origin: map.origin,
                    fingerprint: map.contentFingerprint
                )
            ),
            storage: .init(lastSaved: saved)
        )
    }

    private func policySemanticStatus(
        for map: RobotMapSnapshot,
        fingerprint: String? = nil,
        revision: Int,
        editable: Bool,
        rooms: [SemanticRoom],
        requestID: String? = nil
    ) -> SemanticMapStatusEnvelope {
        let fingerprint = fingerprint ?? map.contentFingerprint
        let reference = SemanticMapReference(
            name: "wohnung",
            version: "20260814T070000123456Z-\(fingerprint.prefix(12))",
            fingerprint: fingerprint,
            frameID: map.frameID,
            width: map.width,
            height: map.height,
            resolution: map.resolution,
            origin: map.origin
        )
        return SemanticMapStatusEnvelope(
            schemaVersion: 1,
            event: "room_created",
            ok: true,
            requestID: requestID,
            message: "Semantische Karte bereit",
            semanticMap: SemanticMapSnapshot(
                mapRef: reference,
                revision: revision,
                rooms: rooms,
                editable: editable
            )
        )
    }

    private func policyRoom() throws -> SemanticRoom {
        try SemanticRoom(
            id: "room-policy",
            name: "Testraum",
            color: "#4FB3A5",
            polygon: [
                MapPoint(x: 1, y: 1),
                MapPoint(x: 5, y: 1),
                MapPoint(x: 5, y: 5),
                MapPoint(x: 1, y: 5)
            ],
            navigationGoal: SemanticNavigationGoal(x: 3, y: 3, yaw: 0)
        )
    }
}
