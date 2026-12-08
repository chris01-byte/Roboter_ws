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
        #expect(frames.count == 13)
        #expect(frames.map { $0["op"] as? String } == [
            "advertise", "advertise", "subscribe", "subscribe", "subscribe",
            "advertise", "subscribe",
            "advertise", "subscribe", "subscribe", "subscribe", "advertise", "subscribe"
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
        // Die App sendet nie Fahrbefehle, keine Navigationsziele und liest
        // keine Fernbedienung; gefahren wird nur über den mission_manager.
        for frame in frames {
            let topic = frame["topic"] as? String
            #expect(topic != "/cmd_vel")
            #expect(topic != "/joy")
            #expect(topic != "/goal_pose")
            #expect(topic != "/initialpose")
        }
    }

    @Test
    func mapSocketTearsDownAllSemanticAndManagerRegistrations() throws {
        let frames = try MapRosbridgeProtocol.connectionTeardownFrames().map(jsonObject)
        #expect(frames.count == 13)
        #expect(frames.map { $0["op"] as? String } == [
            "unsubscribe", "unsubscribe", "unsubscribe", "unadvertise", "unadvertise",
            "unsubscribe", "unadvertise",
            "unsubscribe", "unadvertise", "unsubscribe", "unsubscribe", "unsubscribe", "unadvertise"
        ])
        #expect(frames.map { $0["topic"] as? String } == [
            "/map",
            "/robot_map_manager/status_json",
            "/semantic_map/status_json",
            "/robot_map_manager/command_json",
            "/semantic_map/command_json",
            "/kartierdienst/status_json",
            "/kartierdienst/command_json",
            "/safety/estop",
            "/safety/estop_request",
            "/robot_map_manager/robot_pose",
            "/localization/ready",
            "/mission_manager/status_json",
            "/mission_manager/command_json"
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

// MARK: - K-6b: Amadeus auf der Karte, Fahrziele, Raumfahrt, NOT-AUS
//
// Alle Zahlen sind synthetische Testwerte, keine Koordinaten der Wohnung.

extension RobotMapProtocolTests {
    // MARK: Verbindung

    @Test
    func roomDriveRegistrationsHaveExactFieldsAndMirroredTeardown() throws {
        let setup = try MapRosbridgeProtocol.connectionSetupFrames().map(jsonObject)
        let estopRequest = setup[7]
        #expect(Set(estopRequest.keys) == ["op", "topic", "type"])
        #expect(estopRequest["topic"] as? String == "/safety/estop_request")
        #expect(estopRequest["type"] as? String == "std_msgs/Bool")

        let estop = setup[8]
        #expect(Set(estop.keys) == ["op", "id", "topic", "type", "queue_length"])
        #expect(estop["id"] as? String == "amadeus-map-estop")
        #expect(estop["topic"] as? String == "/safety/estop")
        #expect(estop["type"] as? String == "std_msgs/Bool")

        let pose = setup[9]
        #expect(Set(pose.keys) == ["op", "id", "topic", "type", "throttle_rate", "queue_length"])
        #expect(pose["id"] as? String == "amadeus-robot-pose")
        #expect(pose["topic"] as? String == "/robot_map_manager/robot_pose")
        #expect(pose["type"] as? String == "geometry_msgs/PoseStamped")
        #expect(pose["throttle_rate"] as? Int == 200)
        #expect(pose["queue_length"] as? Int == 1)

        let ready = setup[10]
        #expect(Set(ready.keys) == ["op", "id", "topic", "type", "queue_length"])
        #expect(ready["id"] as? String == "amadeus-localization-ready")
        #expect(ready["topic"] as? String == "/localization/ready")
        #expect(ready["type"] as? String == "std_msgs/Bool")

        let command = setup[11]
        #expect(Set(command.keys) == ["op", "topic", "type"])
        #expect(command["topic"] as? String == "/mission_manager/command_json")
        #expect(command["type"] as? String == "std_msgs/String")

        let status = setup[12]
        #expect(Set(status.keys) == ["op", "id", "topic", "type", "queue_length"])
        #expect(status["id"] as? String == "amadeus-map-mission-status")
        #expect(status["topic"] as? String == "/mission_manager/status_json")
        #expect(status["type"] as? String == "std_msgs/String")

        // Gesendet wird nur auf Befehlsthemen; nie auf Lesethemen wie
        // /safety/estop oder /localization/ready (ein gefälschtes „frei“
        // oder „bestätigt“ gäbe sonst die Fahrt frei).
        let advertised = setup
            .filter { $0["op"] as? String == "advertise" }
            .compactMap { $0["topic"] as? String }
        #expect(Set(advertised) == [
            "/robot_map_manager/command_json",
            "/semantic_map/command_json",
            "/kartierdienst/command_json",
            "/safety/estop_request",
            "/mission_manager/command_json"
        ])
        #expect(advertised.count == 5)

        // Jede Abo-ID genau einmal; jedes Abo und jede Ankündigung wird
        // beim Abbau mit derselben ID bzw. demselben Thema zurückgenommen.
        let teardown = try MapRosbridgeProtocol.connectionTeardownFrames().map(jsonObject)
        let subscriptions = setup.filter { $0["op"] as? String == "subscribe" }
        let ids = subscriptions.compactMap { $0["id"] as? String }
        #expect(ids.count == subscriptions.count)
        #expect(Set(ids).count == ids.count)
        for subscription in subscriptions {
            #expect(teardown.filter {
                $0["op"] as? String == "unsubscribe" &&
                    $0["id"] as? String == subscription["id"] as? String &&
                    $0["topic"] as? String == subscription["topic"] as? String
            }.count == 1)
        }
        for advertisement in setup where advertisement["op"] as? String == "advertise" {
            #expect(teardown.filter {
                $0["op"] as? String == "unadvertise" &&
                    $0["topic"] as? String == advertisement["topic"] as? String
            }.count == 1)
        }
    }

    // MARK: Position von Amadeus

    @Test
    func decodesRobotPoseWithYawFromQuaternion() throws {
        let frame = try k6bPoseFrame(x: 1.2, y: -0.4, yaw: .pi / 2)
        let pose = try #require(try MapRosbridgeProtocol.decodeRobotPose(from: frame))
        #expect(pose.frameID == "map")
        #expect(abs(pose.position.x - 1.2) < 1e-12)
        #expect(abs(pose.position.y + 0.4) < 1e-12)
        #expect(abs(pose.yaw - .pi / 2) < 1e-9)

        let trimmed = try #require(try MapRosbridgeProtocol.decodeRobotPose(
            from: try k6bPoseFrame(x: 0, y: 0, yaw: 0, frameID: "  map ")
        ))
        #expect(trimmed.frameID == "map")
        #expect(trimmed.yaw == 0)
    }

    @Test
    func robotPoseDecoderIgnoresForeignTopicsAndOps() throws {
        #expect(try MapRosbridgeProtocol.decodeRobotPose(
            from: try k6bPoseFrame(x: 1, y: 1, yaw: 0, topic: "/amcl_pose")
        ) == nil)
        #expect(try MapRosbridgeProtocol.decodeRobotPose(
            from: #"{"op":"status","level":"warning","msg":"x"}"#
        ) == nil)
        #expect(throws: MapRosbridgeProtocolError.invalidTextFrame) {
            try MapRosbridgeProtocol.decodeRobotPose(from: "{kein json")
        }
    }

    @Test
    func rejectsRobotPoseWithInvalidOrientationOrFrame() throws {
        // Nullquaternion, nicht normiert, leerer Frame, Steuerzeichen im Frame.
        let invalidFrames = [
            try k6bPoseFrame(x: 1, y: 1, yaw: 0, quaternion: (0, 0, 0, 0)),
            try k6bPoseFrame(x: 1, y: 1, yaw: 0, quaternion: (0, 0, 0, 2)),
            try k6bPoseFrame(x: 1, y: 1, yaw: 0, quaternion: (0, 0, 0.5, 0.5)),
            try k6bPoseFrame(x: 1, y: 1, yaw: 0, frameID: "   "),
            try k6bPoseFrame(x: 1, y: 1, yaw: 0, frameID: "map\u{7}")
        ]
        for frame in invalidFrames {
            #expect(throws: MapRosbridgeProtocolError.invalidRobotPose) {
                try MapRosbridgeProtocol.decodeRobotPose(from: frame)
            }
        }
        // Fehlende Orientierung.
        let missing = #"{"op":"publish","topic":"/robot_map_manager/robot_pose","#
            + #""msg":{"header":{"frame_id":"map"},"pose":{"position":{"x":1,"y":2,"z":0}}}}"#
        #expect(throws: MapRosbridgeProtocolError.invalidRobotPose) {
            try MapRosbridgeProtocol.decodeRobotPose(from: missing)
        }
        // Nicht darstellbare Zahl: wird nie zu einem Punkt.
        let overflow = #"{"op":"publish","topic":"/robot_map_manager/robot_pose","#
            + #""msg":{"header":{"frame_id":"map"},"pose":{"position":{"x":1e400,"y":0,"z":0},"#
            + #""orientation":{"x":0,"y":0,"z":0,"w":1}}}}"#
        #expect(throws: (any Error).self) {
            try MapRosbridgeProtocol.decodeRobotPose(from: overflow)
        }
        // Dieselbe Prüfung direkt am Modell (nicht endliche Werte).
        #expect(throws: RobotPoseValidationError.invalidPose) {
            try RobotPose(
                positionX: .nan, positionY: 0, positionZ: 0,
                orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1,
                frameID: "map"
            )
        }
        #expect(throws: RobotPoseValidationError.invalidPose) {
            try RobotPose(
                positionX: 0, positionY: 0, positionZ: .infinity,
                orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1,
                frameID: "map"
            )
        }
    }

    @Test
    func decodesLocalizationReadyAndRejectsNonBooleans() throws {
        let readyTrue = #"{"op":"publish","topic":"/localization/ready","msg":{"data":true}}"#
        let readyFalse = #"{"op":"publish","topic":"/localization/ready","msg":{"data":false}}"#
        #expect(try MapRosbridgeProtocol.decodeLocalizationReady(from: readyTrue) == true)
        #expect(try MapRosbridgeProtocol.decodeLocalizationReady(from: readyFalse) == false)
        #expect(try MapRosbridgeProtocol.decodeLocalizationReady(
            from: #"{"op":"publish","topic":"/safety/estop","msg":{"data":true}}"#
        ) == nil)
        for invalid in [
            #"{"op":"publish","topic":"/localization/ready","msg":{"data":"true"}}"#,
            #"{"op":"publish","topic":"/localization/ready","msg":{"data":1}}"#,
            #"{"op":"publish","topic":"/localization/ready"}"#
        ] {
            #expect(throws: MapRosbridgeProtocolError.invalidLocalizationReady) {
                try MapRosbridgeProtocol.decodeLocalizationReady(from: invalid)
            }
        }
    }

    @Test
    func estopAndMissionStatusUseTheControlTabDecoding() throws {
        #expect(try MapRosbridgeProtocol.decodeEstop(
            from: #"{"op":"publish","topic":"/safety/estop","msg":{"data":true}}"#
        ) == true)
        #expect(try MapRosbridgeProtocol.decodeEstop(
            from: #"{"op":"publish","topic":"/safety/estop","msg":{"data":false}}"#
        ) == false)
        #expect(try MapRosbridgeProtocol.decodeEstop(
            from: #"{"op":"publish","topic":"/safety/estop","msg":{"data":"ja"}}"#
        ) == nil)
        #expect(try MapRosbridgeProtocol.decodeEstop(
            from: #"{"op":"publish","topic":"/localization/ready","msg":{"data":true}}"#
        ) == nil)

        let statusFrame = try stringTopicFrame(
            topic: "/mission_manager/status_json",
            inner: k6bMissionStatusObject(
                state: "running",
                phase: "fahre_zum_raum",
                message: "Fahrt zu 'Testraum'",
                activeCommand: ["type": "go_to_room", "room": "Testraum", "room_id": "room-policy"]
            )
        )
        let status = try #require(try MapRosbridgeProtocol.decodeMissionStatus(from: statusFrame))
        #expect(status.state == "running")
        #expect(status.activeCommand == RobotCommand(
            type: "go_to_room",
            room: "Testraum",
            roomID: "room-policy"
        ))
        var incomplete = k6bMissionStatusObject(state: "idle")
        incomplete.removeValue(forKey: "time")
        #expect(throws: RosbridgeProtocolError.self) {
            try MapRosbridgeProtocol.decodeMissionStatus(
                from: try stringTopicFrame(topic: "/mission_manager/status_json", inner: incomplete)
            )
        }
    }

    // MARK: Frische und Punkt

    @Test
    func liveSignalFreshnessUsesTheAppClockWithExactBounds() {
        let received = Date(timeIntervalSinceReferenceDate: 1_000)
        #expect(RobotLiveSignalPolicy.poseMaximumAge == 1.5)
        #expect(RobotLiveSignalPolicy.localizationReadyMaximumAge == 1.5)
        #expect(RobotLiveSignalPolicy.isFresh(
            receivedAt: received, now: received.addingTimeInterval(1.5), maximumAge: 1.5
        ))
        #expect(!RobotLiveSignalPolicy.isFresh(
            receivedAt: received, now: received.addingTimeInterval(1.501), maximumAge: 1.5
        ))
        // Empfang „in der Zukunft“ (Uhr zurückgestellt) ist nicht frisch.
        #expect(!RobotLiveSignalPolicy.isFresh(
            receivedAt: received, now: received.addingTimeInterval(-0.1), maximumAge: 1.5
        ))
        #expect(!RobotLiveSignalPolicy.isFresh(receivedAt: nil, now: received, maximumAge: 1.5))

        #expect(RobotLiveSignalPolicy.freshLocalizationReady(
            value: true, receivedAt: received, now: received.addingTimeInterval(1.4)
        ) == true)
        #expect(RobotLiveSignalPolicy.freshLocalizationReady(
            value: false, receivedAt: received, now: received.addingTimeInterval(1.4)
        ) == false)
        #expect(RobotLiveSignalPolicy.freshLocalizationReady(
            value: true, receivedAt: received, now: received.addingTimeInterval(1.6)
        ) == nil)
        #expect(RobotLiveSignalPolicy.freshLocalizationReady(
            value: nil, receivedAt: nil, now: received
        ) == nil)

        #expect(RobotLiveSignalPolicy.confirmation(freshLocalizationReady: true) == .confirmed)
        #expect(RobotLiveSignalPolicy.confirmation(freshLocalizationReady: false) == .notConfirmed)
        #expect(RobotLiveSignalPolicy.confirmation(freshLocalizationReady: nil) == .unknown)
        #expect(RobotPoseConfirmation.confirmed.caption == "Standort bestätigt")
        #expect(RobotPoseConfirmation.notConfirmed.caption == "Standort noch nicht bestätigt")
        #expect(RobotPoseConfirmation.unknown.caption == "Position")
    }

    @Test
    func robotMarkerShowsOnlyFreshPoseInTheFrameOfTheLiveMap() throws {
        let map = try k6bGridMap()
        let now = Date(timeIntervalSinceReferenceDate: 5_000)
        let pose = try RobotPose(
            positionX: 1, positionY: 1, positionZ: 0,
            orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1,
            frameID: "map"
        )
        func marker(
            pose: RobotPose? = pose,
            poseAge: TimeInterval = 0.2,
            mapIsLive: Bool = true,
            ready: Bool? = nil,
            readyAge: TimeInterval = 0.2
        ) -> RobotPoseMarkerState {
            RobotLiveSignalPolicy.markerState(
                pose: pose,
                poseReceivedAt: now.addingTimeInterval(-poseAge),
                map: map,
                mapIsLive: mapIsLive,
                localizationReady: ready,
                localizationReadyReceivedAt: ready == nil ? nil : now.addingTimeInterval(-readyAge),
                now: now
            )
        }

        // Handkartierung: kein /localization/ready -> neutraler Punkt „Position“.
        #expect(marker() == .visible(pose, .unknown))
        #expect(marker().caption == "Position")
        #expect(marker(ready: true) == .visible(pose, .confirmed))
        #expect(marker(ready: true).caption == "Standort bestätigt")
        #expect(marker(ready: false) == .visible(pose, .notConfirmed))
        #expect(marker(ready: false).caption == "Standort noch nicht bestätigt")
        // Bestätigung älter als 1,5 s färbt nicht mehr: Punkt neutral.
        #expect(marker(ready: true, readyAge: 1.5) == .visible(pose, .confirmed))
        #expect(marker(ready: true, readyAge: 1.6) == .visible(pose, .unknown))
        // Kein alter Punkt: 1,5 s ohne neue Position, dann nichts mehr.
        #expect(marker(poseAge: 1.5) == .visible(pose, .unknown))
        #expect(marker(poseAge: 1.51) == .hidden)
        #expect(marker(pose: nil) == .hidden)
        #expect(marker(mapIsLive: false) == .hidden)

        let odomPose = try RobotPose(
            positionX: 1, positionY: 1, positionZ: 0,
            orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1,
            frameID: "odom"
        )
        #expect(marker(pose: odomPose) == .hidden)
        #expect(RobotLiveSignalPolicy.frameMatches(poseFrameID: "map", mapFrameID: "map"))
        #expect(RobotLiveSignalPolicy.frameMatches(poseFrameID: "map", mapFrameID: ""))
        #expect(RobotLiveSignalPolicy.frameMatches(poseFrameID: "map", mapFrameID: "  "))
        #expect(!RobotLiveSignalPolicy.frameMatches(poseFrameID: "odom", mapFrameID: ""))
        #expect(!RobotLiveSignalPolicy.frameMatches(poseFrameID: "map", mapFrameID: "karte"))

        let outside = try RobotPose(
            positionX: 2.5, positionY: 1, positionZ: 0,
            orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1,
            frameID: "map"
        )
        #expect(marker(pose: outside, ready: true) == .outsideMap(.confirmed))
        #expect(marker(pose: outside).caption == "Position außerhalb der Karte")
        #expect(RobotPoseMarkerState.hidden.caption == nil)
    }

    @Test
    func mapContainsRespectsRotatedOrigin() throws {
        let halfSqrt = sqrt(0.5)
        // 2 m × 1 m, um 90° gedreht: Karten-x zeigt nach Welt-y.
        let map = try RobotMapSnapshot(
            width: 20,
            height: 10,
            resolution: 0.1,
            origin: RobotMapOrigin(
                positionX: 0, positionY: 0, positionZ: 0,
                orientationX: 0, orientationY: 0, orientationZ: halfSqrt, orientationW: halfSqrt
            ),
            frameID: "map",
            cells: [Int](repeating: 0, count: 200)
        )
        #expect(map.contains(MapPoint(x: -0.5, y: 1.0)))
        #expect(!map.contains(MapPoint(x: 0.5, y: 1.0)))
        #expect(!map.contains(MapPoint(x: -0.5, y: 2.1)))
        #expect(!map.contains(MapPoint(x: .nan, y: 1.0)))
        let local = map.gridMeters(for: MapPoint(x: -0.5, y: 1.0))
        #expect(abs(local.x - 1.0) < 1e-12)
        #expect(abs(local.y - 0.5) < 1e-12)
    }

    @Test
    func screenDirectionFollowsYawOriginMirroringAndRotation() throws {
        let map = try k6bGridMap()
        let transform = RobotMapViewportTransform(
            map: map, viewportWidth: 300, viewportHeight: 300, scale: 2.5, offsetX: 17, offsetY: -9
        )
        let point = MapPoint(x: 1, y: 1)
        func direction(_ yaw: Double, _ transform: RobotMapViewportTransform) throws -> ViewportPoint {
            try #require(transform.screenDirection(at: point, yaw: yaw))
        }
        // origin-yaw 0: 0° rechts, +90° oben, ±180° links, -90° unten.
        let right = try direction(0, transform)
        #expect(abs(right.x - 1) < 1e-9 && abs(right.y) < 1e-9)
        let up = try direction(.pi / 2, transform)
        #expect(abs(up.x) < 1e-9 && abs(up.y + 1) < 1e-9)
        let left = try direction(.pi, transform)
        #expect(abs(left.x + 1) < 1e-9 && abs(left.y) < 1e-9)
        let leftNegative = try direction(-.pi, transform)
        #expect(abs(leftNegative.x + 1) < 1e-9 && abs(leftNegative.y) < 1e-9)
        let down = try direction(-.pi / 2, transform)
        #expect(abs(down.x) < 1e-9 && abs(down.y - 1) < 1e-9)

        // origin-yaw +90°: Blick entlang Welt-y zeigt entlang Karten-x (rechts).
        let halfSqrt = sqrt(0.5)
        let rotatedMap = try RobotMapSnapshot(
            width: 40, height: 40, resolution: 0.05,
            origin: RobotMapOrigin(
                positionX: 2, positionY: 0, positionZ: 0,
                orientationX: 0, orientationY: 0, orientationZ: halfSqrt, orientationW: halfSqrt
            ),
            frameID: "map",
            cells: [Int](repeating: 0, count: 1_600)
        )
        let rotatedTransform = RobotMapViewportTransform(
            map: rotatedMap, viewportWidth: 300, viewportHeight: 300, scale: 1, offsetX: 0, offsetY: 0
        )
        let alongY = try #require(rotatedTransform.screenDirection(at: MapPoint(x: 1, y: 1), yaw: .pi / 2))
        #expect(abs(alongY.x - 1) < 1e-9 && abs(alongY.y) < 1e-9)
        let alongX = try #require(rotatedTransform.screenDirection(at: MapPoint(x: 1, y: 1), yaw: 0))
        #expect(abs(alongX.x) < 1e-9 && abs(alongX.y - 1) < 1e-9)

        // Gedrehte Ansicht (Geste +90°): 0° zeigt nach unten.
        let gestureRotated = RobotMapViewportTransform(
            map: map, viewportWidth: 300, viewportHeight: 300, scale: 1, offsetX: 0, offsetY: 0,
            rotationRadians: .pi / 2
        )
        let rotatedRight = try direction(0, gestureRotated)
        #expect(abs(rotatedRight.x) < 1e-9 && abs(rotatedRight.y - 1) < 1e-9)

        // Dieselbe Transformation wie die Raumziele: Spitze liegt auf der
        // Linie zum 1 m entfernten Kartenpunkt.
        let start = transform.screenPoint(for: point)
        let ahead = transform.screenPoint(for: MapPoint(x: 1 + cos(0.7), y: 1 + sin(0.7)))
        let expected = try direction(0.7, transform)
        let length = hypot(ahead.x - start.x, ahead.y - start.y)
        #expect(abs((ahead.x - start.x) / length - expected.x) < 1e-9)
        #expect(abs((ahead.y - start.y) / length - expected.y) < 1e-9)

        #expect(transform.screenDirection(at: point, yaw: .nan) == nil)
        #expect(transform.screenDirection(at: MapPoint(x: .infinity, y: 0), yaw: 0) == nil)
    }

    @Test
    func anglesAreNormalizedToPlusMinusPi() throws {
        #expect(MapAngle.normalized(1.0) == 1.0)
        #expect(MapAngle.normalized(.pi) == .pi)
        #expect(MapAngle.normalized(-.pi) == -.pi)
        let wrapped = try #require(MapAngle.normalized(3 * .pi / 2))
        #expect(abs(wrapped + .pi / 2) < 1e-12)
        let wrappedNegative = try #require(MapAngle.normalized(-3 * .pi / 2))
        #expect(abs(wrappedNegative - .pi / 2) < 1e-12)
        let seven = try #require(MapAngle.normalized(7))
        #expect(abs(seven - (7 - 2 * .pi)) < 1e-12)
        for value in stride(from: -50.0, through: 50.0, by: 0.37) {
            let normalized = try #require(MapAngle.normalized(value))
            #expect(normalized >= -.pi && normalized <= .pi)
            #expect(abs(sin(normalized) - sin(value)) < 1e-9)
            #expect(abs(cos(normalized) - cos(value)) < 1e-9)
        }
        #expect(MapAngle.normalized(.nan) == nil)
        #expect(MapAngle.normalized(.infinity) == nil)
    }

    // MARK: Fahrziel prüfen

    @Test
    func goalClearanceNeedsSixtyCentimetersWithoutOccupiedOrUnknownCells() throws {
        let room = k6bRoomPolygon()
        let goal = MapPoint(x: 1.0, y: 1.0)
        func validate(
            _ map: RobotMapSnapshot,
            _ point: MapPoint = goal,
            yaw: Double = 0.3
        ) -> Result<SemanticNavigationGoal, NavigationGoalProblem> {
            NavigationGoalPolicy.validatedGoal(
                x: point.x, y: point.y, yaw: yaw, roomPolygon: room, map: map
            )
        }
        #expect(NavigationGoalPolicy.minimumClearanceMeters == 0.60)
        #expect(NavigationGoalPolicy.minimumClearanceCentimeters == 60)
        #expect(NavigationGoalPolicy.occupiedThreshold == 65)

        // Ganz frei: Fahrziel unverändert übernommen.
        #expect(try validate(try k6bGridMap()).get() == SemanticNavigationGoal(x: 1, y: 1, yaw: 0.3))

        // Belegte Zelle 55 cm entfernt: gesperrt; 65 cm entfernt: frei.
        #expect(validate(try k6bGridMap(cells: [(31, 20, 100)])) == .failure(.tooCloseToObstacle))
        #expect(try validate(try k6bGridMap(cells: [(33, 20, 100)])).get().x == 1)
        // 50 cm galten bis 08.12.2026 als frei (45 cm), jetzt nicht mehr.
        #expect(validate(try k6bGridMap(cells: [(30, 20, 100)])) == .failure(.tooCloseToObstacle))
        // Euklidisch, nicht quadratisch: diagonal 77,8 cm entfernt (in jeder
        // Achse 55 cm) ist frei, diagonal 56,6 cm entfernt nicht.
        #expect(try validate(try k6bGridMap(cells: [(31, 31, 100)])).get().y == 1)
        #expect(validate(try k6bGridMap(cells: [(28, 28, 100)])) == .failure(.tooCloseToObstacle))
        // Schwelle: 64 gilt als frei, ab 65 belegt.
        #expect(try validate(try k6bGridMap(cells: [(21, 20, 64)])).get().x == 1)
        #expect(validate(try k6bGridMap(cells: [(21, 20, 65)])) == .failure(.tooCloseToObstacle))
        // Unbekannt (-1) gilt nicht als frei, auch 55 cm entfernt.
        #expect(validate(try k6bGridMap(cells: [(24, 22, -1)])) == .failure(.tooCloseToUnknown))
        #expect(validate(try k6bGridMap(cells: [(8, 20, -1)])) == .failure(.tooCloseToUnknown))
        #expect(try validate(try k6bGridMap(cells: [(6, 20, -1)])).get().x == 1)
        // Belegt hat Vorrang vor unbekannt.
        #expect(
            validate(try k6bGridMap(cells: [(24, 22, -1), (21, 21, 100)])) ==
                .failure(.tooCloseToObstacle)
        )
        // Kreis ragt über den Kartenrand: dort ist nichts bekannt.
        #expect(validate(try k6bGridMap(), MapPoint(x: 0.3, y: 1.0)) == .failure(.tooCloseToUnknown))
        #expect(validate(try k6bGridMap(), MapPoint(x: 0.55, y: 1.0)) == .failure(.tooCloseToUnknown))
        #expect(try validate(try k6bGridMap(), MapPoint(x: 0.65, y: 1.0)).get().x == 0.65)
        // Außerhalb der Karte, aber im Raum.
        #expect(validate(try k6bGridMap(), MapPoint(x: 2.5, y: 1.0)) == .failure(.outsideMap))
        // Außerhalb des Raums und auf seiner Grenze (strikt innen verlangt).
        #expect(validate(try k6bGridMap(), MapPoint(x: 3.5, y: 1.0)) == .failure(.outsideRoom))
        #expect(validate(try k6bGridMap(), MapPoint(x: 3.0, y: 1.0)) == .failure(.outsideRoom))
        // Ungültige Werte.
        #expect(validate(try k6bGridMap(), MapPoint(x: .nan, y: 1.0)) == .failure(.notFinite))
        #expect(validate(try k6bGridMap(), yaw: .infinity) == .failure(.notFinite))
        // Blickrichtung wird auf [-π, π] gebracht.
        let wrapped = try validate(try k6bGridMap(), yaw: 4.0).get()
        #expect(abs(wrapped.yaw - (4.0 - 2 * .pi)) < 1e-12)

        #expect(
            NavigationGoalProblem.tooCloseToObstacle.localizedDescription ==
                "Zu nah an Wand oder Möbel (mindestens 60 cm frei)"
        )
        #expect(
            NavigationGoalProblem.tooCloseToUnknown.localizedDescription ==
                "Zu nah an unbekannter Fläche (mindestens 60 cm frei)"
        )
    }

    @Test
    func goalForExistingRoomKeepsIdentityAndUsesTheBoundUpsertContract() throws {
        let room = try policyRoom()
        let newGoal = SemanticNavigationGoal(x: 2, y: 4, yaw: -1.5)
        let updated = try NavigationGoalPolicy.room(room, withGoal: newGoal)
        #expect(updated.id == room.id)
        #expect(updated.name == room.name)
        #expect(updated.color == room.color)
        #expect(updated.polygon == room.polygon)
        #expect(updated.navigationGoal == newGoal)

        let fingerprint = String(repeating: "d", count: 64)
        let frame = try MapRosbridgeProtocol.upsertRoomFrame(
            room: updated,
            mapFingerprint: fingerprint,
            baseRevision: 5,
            requestID: "ios-room-goal"
        )
        #expect(try jsonObject(frame)["topic"] as? String == "/semantic_map/command_json")
        let command = try innerCommand(frame)
        #expect(Set(command.keys) == [
            "command", "request_id", "map_fingerprint", "base_revision", "room"
        ])
        #expect(command["command"] as? String == "upsert_room")
        #expect(command["request_id"] as? String == "ios-room-goal")
        #expect(command["map_fingerprint"] as? String == fingerprint)
        #expect(command["base_revision"] as? Int == 5)
        let roomPayload = try #require(command["room"] as? [String: Any])
        #expect(roomPayload["id"] as? String == "room-policy")
        #expect(roomPayload["name"] as? String == "Testraum")
        let goalPayload = try #require(roomPayload["navigation_goal"] as? [String: Any])
        #expect(goalPayload["x"] as? Double == 2)
        #expect(goalPayload["y"] as? Double == 4)
        #expect(goalPayload["yaw"] as? Double == -1.5)

        // Fahrziel entfernen: derselbe Raum ohne navigation_goal.
        let cleared = try NavigationGoalPolicy.room(room, withGoal: nil)
        #expect(cleared.id == room.id && cleared.navigationGoal == nil)
        let clearedPayload = try #require(try innerCommand(
            MapRosbridgeProtocol.upsertRoomFrame(
                room: cleared,
                mapFingerprint: fingerprint,
                baseRevision: 6,
                requestID: "ios-room-goal-clear"
            )
        )["room"] as? [String: Any])
        #expect(clearedPayload["navigation_goal"] == nil)
        #expect(clearedPayload["id"] as? String == "room-policy")

        // Bestätigung: derselbe Raum mit höherer Revision gilt als angenommen.
        let map = try policyMap()
        #expect(SemanticMapClientPolicy.validateMutationAcknowledgement(
            policySemanticStatus(
                for: map, revision: 6, editable: true, rooms: [updated], requestID: "ios-room-goal"
            ),
            expectedRequestID: "ios-room-goal",
            mapIsLive: true,
            currentMap: map,
            managerStatus: policyManager(for: map, hasLastSaved: true),
            expectedFingerprint: map.contentFingerprint,
            baseRevision: 5,
            expectation: .upsert(roomID: room.id)
        ) == .accepted)

        // Ein Ziel außerhalb des Raums lässt sich gar nicht erst bauen.
        #expect(throws: SemanticMapValidationError.navigationGoalOutsideRoom) {
            try NavigationGoalPolicy.room(room, withGoal: SemanticNavigationGoal(x: 9, y: 9, yaw: 0))
        }
    }

    @Test
    func goalFromRobotPoseNeedsConfirmationWhenTheTopicIsAvailable() throws {
        let pose = try RobotPose(
            positionX: 1, positionY: 1.5, positionZ: 0,
            orientationX: 0, orientationY: 0, orientationZ: sin(0.4), orientationW: cos(0.4),
            frameID: "map"
        )
        #expect(RobotLiveSignalPolicy.goalFromRobotPose(
            marker: .visible(pose, .confirmed),
            localizationExpected: true
        ) == .available(x: 1, y: 1.5, yaw: pose.yaw, confirmed: true))
        #expect(abs(pose.yaw - 0.8) < 1e-12)
        if case .blocked = RobotLiveSignalPolicy.goalFromRobotPose(
            marker: .visible(pose, .notConfirmed),
            localizationExpected: true
        ) {} else {
            Issue.record("Ein nicht bestätigter Standort darf kein Fahrziel liefern")
        }
        if case .blocked = RobotLiveSignalPolicy.goalFromRobotPose(
            marker: .visible(pose, .unknown),
            localizationExpected: true
        ) {} else {
            Issue.record("Im Raumfahrt-Betrieb braucht es eine frische Bestätigung")
        }
        // Thema nicht verfügbar (Handkartierung): nur mit Warnung.
        #expect(RobotLiveSignalPolicy.goalFromRobotPose(
            marker: .visible(pose, .unknown),
            localizationExpected: false
        ) == .available(x: 1, y: 1.5, yaw: pose.yaw, confirmed: false))
        #expect(RobotLiveSignalPolicy.goalFromRobotPose(
            marker: .hidden,
            localizationExpected: false
        ) == .blocked("Keine aktuelle Position von Amadeus."))
        #expect(RobotLiveSignalPolicy.goalFromRobotPose(
            marker: .outsideMap(.confirmed),
            localizationExpected: true
        ) == .blocked("Die Position von Amadeus liegt außerhalb der Karte."))
    }

    // MARK: Raumfahrt

    @Test
    func goToRoomAndCancelPayloadsMatchTheMissionManagerContract() throws {
        let room = try policyRoom()
        let frame = try MapRosbridgeProtocol.goToRoomFrame(room: room)
        let outer = try jsonObject(frame)
        #expect(Set(outer.keys) == ["op", "topic", "msg"])
        #expect(outer["op"] as? String == "publish")
        #expect(outer["topic"] as? String == "/mission_manager/command_json")
        #expect(try innerCommandText(frame) ==
            #"{"room":"Testraum","room_id":"room-policy","type":"go_to_room"}"#)

        let umlautRoom = try SemanticRoom(
            id: "room-kueche",
            name: "Küche",
            color: nil,
            polygon: k6bRoomPolygon(),
            navigationGoal: SemanticNavigationGoal(x: 1, y: 1, yaw: 0)
        )
        let umlaut = try innerCommand(MapRosbridgeProtocol.goToRoomFrame(room: umlautRoom))
        #expect(umlaut["room"] as? String == "Küche")
        #expect(umlaut["room_id"] as? String == "room-kueche")
        #expect(umlaut["type"] as? String == "go_to_room")

        let cancel = try MapRosbridgeProtocol.cancelMissionFrame()
        #expect(try jsonObject(cancel)["topic"] as? String == "/mission_manager/command_json")
        #expect(try innerCommandText(cancel) == #"{"type":"cancel"}"#)

        let withoutGoal = try SemanticRoom(
            id: "room-ohne-ziel", name: "Flur", color: nil, polygon: k6bRoomPolygon()
        )
        #expect(RoomDrivePolicy.goToRoomCommand(for: withoutGoal) == nil)
        #expect(throws: MapRosbridgeProtocolError.invalidCommand) {
            try MapRosbridgeProtocol.goToRoomFrame(room: withoutGoal)
        }

        // Der Reiter „Steuerung“ sendet weiterhin ohne room_id.
        let control = try jsonObject(try innerCommandText(
            RosbridgeProtocol.commandFrame(RobotCommand(type: "go_to_room", room: "Küche"))
        ))
        #expect(control["room_id"] == nil)

        let estop = try jsonObject(MapRosbridgeProtocol.estopRequestFrame(active: true))
        #expect(estop["topic"] as? String == "/safety/estop_request")
        #expect((estop["msg"] as? [String: Any])?["data"] as? Bool == true)
        let release = try jsonObject(MapRosbridgeProtocol.estopRequestFrame(active: false))
        #expect((release["msg"] as? [String: Any])?["data"] as? Bool == false)
    }

    @Test
    func driveButtonNeedsEstopClearLocalizationMissionIdleAndConnection() throws {
        let room = try policyRoom()
        let map = try policyMap()
        let ready = try k6bSignals()
        #expect(RoomDrivePolicy.blockingReason(ready) == nil)
        #expect(RoomDrivePolicy.blockingReason(ready, room: room, map: map) == nil)
        #expect(RoomDrivePolicy.canDrive(ready, to: room, map: map))

        func reason(_ change: (inout RoomDriveSignals) throws -> Void) throws -> String? {
            var signals = ready
            try change(&signals)
            #expect(!RoomDrivePolicy.canDrive(signals, to: room, map: map))
            // Ohne Raumbezug derselbe Grund.
            #expect(RoomDrivePolicy.blockingReason(signals) ==
                RoomDrivePolicy.blockingReason(signals, room: room, map: map))
            return RoomDrivePolicy.blockingReason(signals, room: room, map: map)
        }
        #expect(try reason { $0.connectionUp = false } == "Keine Verbindung zu Amadeus.")
        #expect(try reason { $0.estopIsFresh = false } == "NOT-AUS-Zustand unbekannt.")
        #expect(try reason { $0.estopActive = nil } == "NOT-AUS-Zustand unbekannt.")
        #expect(try reason { $0.estopActive = true } == "NOT-AUS ist aktiv.")
        #expect(try reason { $0.localizationReady = nil } == "Standort nicht bestätigt.")
        #expect(try reason { $0.localizationReady = false } == "Standort nicht bestätigt.")
        #expect(try reason { $0.missionStatusIsFresh = false } == "Kein aktueller Missionsstatus.")
        #expect(try reason { $0.missionStatus = nil } == "Kein aktueller Missionsstatus.")
        #expect(try reason {
            $0.missionStatus = try self.k6bMissionStatus(state: "running")
        } == "Eine Fahrt läuft.")
        #expect(try reason {
            $0.missionStatus = try self.k6bMissionStatus(state: "running", cancelPending: true)
        } == "Abbruch läuft.")
        #expect(try reason { $0.cancelRequestPending = true } == "Abbruch läuft.")
        #expect(try reason { $0.driveRequestPending = true } ==
            "Auftrag gesendet – warte auf Bestätigung.")
        // Eigene Raumänderung offen: ihre neue Revision bräche die Fahrt ab.
        #expect(try reason { $0.roomWritePending = true } ==
            "Ein Raum wird gerade gespeichert – erst danach hinfahren.")
        #expect(RoomDrivePolicy.roomWritePendingReason ==
            "Ein Raum wird gerade gespeichert – erst danach hinfahren.")
        // Ohne frischen, bestätigten Punkt von Amadeus: gesperrt (fail-closed),
        // denn „schon am Fahrziel“ ist dann nicht prüfbar.
        #expect(try reason { $0.robotPoseMarker = .hidden } == "Keine aktuelle Position von Amadeus.")
        #expect(try reason { $0.robotPoseMarker = .outsideMap(.confirmed) } ==
            "Die Position von Amadeus liegt außerhalb der Karte.")
        #expect(try reason {
            $0.robotPoseMarker = .visible(try self.barPose(x: 1.5, y: 1.5, yaw: 0), .unknown)
        } == "Standort nicht bestätigt.")
        #expect(try reason {
            $0.robotPoseMarker = .visible(try self.barPose(x: 1.5, y: 1.5, yaw: 0), .notConfirmed)
        } == "Standort nicht bestätigt.")
        // Die übrigen Gründe kommen vor dem Punkt.
        #expect(try reason {
            $0.robotPoseMarker = .hidden
            $0.missionStatus = try self.k6bMissionStatus(state: "running")
        } == "Eine Fahrt läuft.")
        #expect(try reason {
            $0.robotPoseMarker = .hidden
            $0.estopActive = true
        } == "NOT-AUS ist aktiv.")
        // Die Signal-Vorgabe ist fail-closed: ohne Punkt gesperrt.
        var withoutPose = ready
        withoutPose.robotPoseMarker = RoomDriveSignals(
            connectionUp: true, estopActive: false, estopIsFresh: true, localizationReady: true,
            missionStatus: nil, missionStatusIsFresh: true, driveRequestPending: false,
            cancelRequestPending: false
        ).robotPoseMarker
        #expect(RoomDrivePolicy.blockingReason(withoutPose) == "Keine aktuelle Position von Amadeus.")

        // Nach Ende einer Fahrt ist eine neue möglich.
        for state in ["success", "failed", "canceled"] {
            var finished = ready
            finished.missionStatus = try k6bMissionStatus(state: state)
            #expect(RoomDrivePolicy.canDrive(finished, to: room, map: map))
        }
        let withoutGoal = try SemanticRoom(
            id: "room-ohne-ziel", name: "Flur", color: nil, polygon: k6bRoomPolygon()
        )
        #expect(!RoomDrivePolicy.canDrive(ready, to: withoutGoal, map: map))
        #expect(RoomDrivePolicy.blockingReason(ready, room: withoutGoal, map: map) ==
            "„Flur“ hat kein Fahrziel.")
        #expect(RoomDrivePolicy.storedGoalIssue(for: withoutGoal, map: map) == nil)
    }

    @Test
    func storedGoalIsCheckedAgainstTheLiveMapBeforeDriving() throws {
        let ready = try k6bSignals()
        let room = try SemanticRoom(
            id: "room-alt",
            name: "Altes Ziel",
            color: nil,
            polygon: k6bRoomPolygon(),
            navigationGoal: SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: 0.2)
        )
        let tooTight = "Fahrziel zu eng (mindestens 60 cm frei) – bitte neu setzen"
        #expect(RoomDrivePolicy.storedGoalTooTightReason == tooTight)
        #expect(RoomDrivePolicy.storedGoalInvalidReason == "Fahrziel ungültig – bitte neu setzen")

        // Frei: fahrbar.
        let free = try k6bGridMap()
        #expect(RoomDrivePolicy.storedGoalIssue(for: room, map: free) == nil)
        #expect(RoomDrivePolicy.canDrive(ready, to: room, map: free))

        // Wand 50 cm neben dem gespeicherten Ziel: Mit 45 cm war es gültig,
        // mit 60 cm ist es zu eng; „Hinfahren“ bleibt gesperrt.
        let wall = try k6bGridMap(cells: [(30, 20, 100)])
        #expect(RoomDrivePolicy.storedGoalIssue(for: room, map: wall) == tooTight)
        #expect(!RoomDrivePolicy.canDrive(ready, to: room, map: wall))
        #expect(RoomDrivePolicy.blockingReason(ready, room: room, map: wall) == tooTight)
        // Der allgemeine Grund (ohne Raum) bleibt davon unberührt.
        #expect(RoomDrivePolicy.blockingReason(ready) == nil)
        // Unbekannte Fläche näher als 60 cm: ebenso zu eng.
        let unknown = try k6bGridMap(cells: [(8, 20, -1)])
        #expect(RoomDrivePolicy.storedGoalIssue(for: room, map: unknown) == tooTight)
        #expect(!RoomDrivePolicy.canDrive(ready, to: room, map: unknown))

        // Allgemeine Sperrgründe kommen zuerst.
        var offline = ready
        offline.connectionUp = false
        #expect(RoomDrivePolicy.blockingReason(offline, room: room, map: wall) ==
            "Keine Verbindung zu Amadeus.")

        // Ohne Live-Karte wird nichts geprüft und nichts gesendet.
        #expect(RoomDrivePolicy.storedGoalIssue(for: room, map: nil) == "Keine aktuelle Karte.")
        #expect(!RoomDrivePolicy.canDrive(ready, to: room, map: nil))

        // Ziel im Raum, aber außerhalb der Karte: ungültig, nicht „zu eng“.
        let outside = try SemanticRoom(
            id: "room-aussen",
            name: "Außen",
            color: nil,
            polygon: k6bRoomPolygon(),
            navigationGoal: SemanticNavigationGoal(x: 2.5, y: 1.0, yaw: 0)
        )
        #expect(RoomDrivePolicy.storedGoalIssue(for: outside, map: free) ==
            RoomDrivePolicy.storedGoalInvalidReason)
        #expect(!RoomDrivePolicy.canDrive(ready, to: outside, map: free))
        // Der Befehl selbst bleibt derselbe; gesperrt wird vor dem Senden.
        #expect(RoomDrivePolicy.goToRoomCommand(for: room) ==
            RobotCommand(type: "go_to_room", room: "Altes Ziel", roomID: "room-alt"))
    }

    @Test
    func cancelIsOfferedWhileAMissionRunsEvenWithStaleStatus() throws {
        var signals = try k6bSignals()
        #expect(!RoomDrivePolicy.canCancel(signals))
        signals.missionStatus = try k6bMissionStatus(state: "running")
        #expect(RoomDrivePolicy.canCancel(signals))
        signals.missionStatusIsFresh = false
        signals.estopActive = nil
        signals.localizationReady = nil
        #expect(RoomDrivePolicy.canCancel(signals))
        signals.cancelRequestPending = true
        #expect(!RoomDrivePolicy.canCancel(signals))
        signals.cancelRequestPending = false
        signals.missionStatus = try k6bMissionStatus(state: "running", cancelPending: true)
        #expect(!RoomDrivePolicy.canCancel(signals))
        signals.missionStatus = try k6bMissionStatus(state: "running")
        signals.connectionUp = false
        #expect(!RoomDrivePolicy.canCancel(signals))
    }

    @Test
    func missionRequestOutcomeIsReadOnlyFromStatusChanges() throws {
        let requested = RobotCommand(type: "go_to_room", room: "Testraum", roomID: "room-policy")
        let active: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-policy"]
        let idle = try k6bMissionStatus(state: "idle")

        #expect(RoomDrivePolicy.outcome(
            of: requested, baseline: idle, current: try k6bMissionStatus(state: "running", activeCommand: active)
        ) == .accepted)
        #expect(RoomDrivePolicy.outcome(of: requested, baseline: idle, current: idle) == .waiting)
        // Sofort gescheitert (z. B. Nav2 nicht erreichbar) zählt als angenommen.
        #expect(RoomDrivePolicy.outcome(
            of: requested, baseline: idle, current: try k6bMissionStatus(state: "failed", activeCommand: active)
        ) == .accepted)
        // Die letzte, gleiche Fahrt ist noch als „fertig“ gemeldet: kein Beleg.
        let previous = try k6bMissionStatus(state: "success", activeCommand: active)
        #expect(RoomDrivePolicy.outcome(of: requested, baseline: previous, current: previous) == .waiting)
        // Ablehnung nur, wenn sie neu ist.
        #expect(RoomDrivePolicy.outcome(
            of: requested,
            baseline: idle,
            current: try k6bMissionStatus(state: "idle", lastRejection: "NOT-AUS aktiv oder unbekannt - keine Raumfahrt")
        ) == .rejected("NOT-AUS aktiv oder unbekannt - keine Raumfahrt"))
        let rejectedBefore = try k6bMissionStatus(state: "idle", lastRejection: "Alt")
        #expect(RoomDrivePolicy.outcome(
            of: requested, baseline: rejectedBefore, current: rejectedBefore
        ) == .waiting)
        // Ein Auftrag ohne room_id (Reiter „Steuerung“) ist nicht unserer.
        #expect(RoomDrivePolicy.outcome(
            of: requested,
            baseline: idle,
            current: try k6bMissionStatus(state: "running", activeCommand: ["type": "go_to_room", "room": "Testraum"])
        ) == .waiting)

        let running = try k6bMissionStatus(state: "running", activeCommand: active)
        #expect(RoomDrivePolicy.cancelOutcome(baseline: running, current: running) == .waiting)
        #expect(RoomDrivePolicy.cancelOutcome(
            baseline: running,
            current: try k6bMissionStatus(state: "running", activeCommand: active, cancelPending: true)
        ) == .accepted)
        #expect(RoomDrivePolicy.cancelOutcome(
            baseline: running, current: try k6bMissionStatus(state: "canceled", activeCommand: active)
        ) == .accepted)
        #expect(RoomDrivePolicy.cancelOutcome(
            baseline: running,
            current: try k6bMissionStatus(state: "running", activeCommand: active, lastRejection: "Abbruch wurde bereits angefordert")
        ) == .rejected("Abbruch wurde bereits angefordert"))
    }

    @Test
    func missionStatusLineIsShortAndWithoutDuplicates() throws {
        #expect(RoomDrivePolicy.statusLine(nil, isFresh: false) == "Noch kein Missionsstatus.")
        #expect(RoomDrivePolicy.statusLine(
            try k6bMissionStatus(state: "idle", phase: "bereit", message: "Bereit"), isFresh: true
        ) == "bereit")
        #expect(RoomDrivePolicy.statusLine(
            try k6bMissionStatus(
                state: "running",
                phase: "nav2_ziel_senden",
                message: "Fahrt zu 'Testraum' wird gestartet."
            ),
            isFresh: true
        ) == "läuft · nav2_ziel_senden · Fahrt zu 'Testraum' wird gestartet.")
        #expect(RoomDrivePolicy.statusLine(
            try k6bMissionStatus(state: "running", phase: "fahre_zum_raum", message: "Phase: fahre_zum_raum"),
            isFresh: true
        ) == "läuft · Phase: fahre_zum_raum")
        #expect(RoomDrivePolicy.statusLine(
            try k6bMissionStatus(state: "failed", phase: "fehler", message: "Nav2 hat das Raumziel abgelehnt."),
            isFresh: false
        ) == "Veraltet – fehlgeschlagen · fehler · Nav2 hat das Raumziel abgelehnt.")
        #expect(RoomDrivePolicy.stateLabel("canceled") == "abgebrochen")
        #expect(RoomDrivePolicy.stateLabel(nil) == "unbekannt")
    }

    // MARK: NOT-AUS im Reiter „Karte“

    @Test
    func mapEmergencyStopFollowsWhoCanSendNowInEveryCombination() {
        // Alle 16 Kombinationen: Kartenverbindung kann senden, Steuer-
        // verbindung kann senden, Empfänger auf der Karten- bzw. Steuer-
        // verbindung gesehen.
        var checked = 0
        for mapCanSend in [false, true] {
            for controlCanSend in [false, true] {
                for mapSeen in [false, true] {
                    for controlSeen in [false, true] {
                        let expected: MapEmergencyStopPresentation
                        if mapCanSend {
                            expected = .mapConnection
                        } else if controlCanSend {
                            expected = .controlConnection
                        } else if mapSeen || controlSeen {
                            expected = .noConnection
                        } else {
                            expected = .unavailableNotice
                        }
                        #expect(MapEmergencyStopPolicy.presentation(
                            mapCanSend: mapCanSend,
                            controlCanSend: controlCanSend,
                            mapReceiverSeen: mapSeen,
                            controlReceiverSeen: controlSeen
                        ) == expected)
                        checked += 1
                    }
                }
            }
        }
        #expect(checked == 16)

        // Die gemeldeten Fälle ausdrücklich:
        // Raumfahrt, beide Verbindungen da: Knopf der Kartenverbindung.
        #expect(MapEmergencyStopPolicy.presentation(
            mapCanSend: true, controlCanSend: true, mapReceiverSeen: true, controlReceiverSeen: true
        ) == .mapConnection)
        // Kartenverbindung weg (Empfänger bleibt gemerkt), Steuerverbindung
        // kann senden: deren NOT-AUS, nicht ein gesperrter Kartenknopf.
        #expect(MapEmergencyStopPolicy.presentation(
            mapCanSend: false, controlCanSend: true, mapReceiverSeen: true, controlReceiverSeen: true
        ) == .controlConnection)
        // Beide können nicht senden, Empfänger der Kartenverbindung gemerkt:
        // gesperrt sichtbar, nie ausgeblendet.
        #expect(MapEmergencyStopPolicy.presentation(
            mapCanSend: false, controlCanSend: false, mapReceiverSeen: true, controlReceiverSeen: false
        ) == .noConnection)
        // Ebenso, wenn nur auf der Steuerverbindung ein Empfänger gesehen
        // wurde, sie aber gerade nicht senden kann.
        #expect(MapEmergencyStopPolicy.presentation(
            mapCanSend: false, controlCanSend: false, mapReceiverSeen: false, controlReceiverSeen: true
        ) == .noConnection)
        // Handkartierung: nirgends ein Sicherheitsknoten: Hinweis wie bisher.
        #expect(MapEmergencyStopPolicy.presentation(
            mapCanSend: false, controlCanSend: false, mapReceiverSeen: false, controlReceiverSeen: false
        ) == .unavailableNotice)
        #expect(MapEmergencyStopPolicy.noConnectionText == "NOT-AUS: keine Verbindung")
    }

    @Test
    func mapEmergencyStopTriggersAtOnceAndAsksBeforeEveryRelease() {
        // Auslösen ohne Rückfrage, auch bei unbekanntem oder veraltetem Zustand.
        #expect(MapEmergencyStopPolicy.tapAction(estopActive: nil) == .trigger)
        #expect(MapEmergencyStopPolicy.tapAction(estopActive: false) == .trigger)
        // Freigeben nur über die Rückfrage.
        #expect(MapEmergencyStopPolicy.tapAction(estopActive: true) == .askToRelease)
    }

    @Test
    func confirmedReleaseGoesOnlyThroughTheAskedConnectionWithFreshActiveEstop() {
        let connections: [MapEmergencyStopPresentation] = [
            .mapConnection, .controlConnection, .noConnection, .unavailableNotice
        ]
        for target in connections {
            for current in connections {
                for mapActive in [false, true] {
                    for controlActive in [false, true] {
                        let route = MapEmergencyStopPolicy.releaseRoute(
                            confirmedFor: target,
                            current: current,
                            mapEstopFreshlyActive: mapActive,
                            controlEstopFreshlyActive: controlActive
                        )
                        let expected: MapEmergencyStopPresentation?
                        switch (target, current == target) {
                        case (.mapConnection, true):
                            expected = mapActive ? .mapConnection : nil
                        case (.controlConnection, true):
                            expected = controlActive ? .controlConnection : nil
                        default:
                            expected = nil
                        }
                        #expect(route == expected)
                    }
                }
            }
        }
        // Rückfrage für die Kartenverbindung, inzwischen sendet die
        // Steuerverbindung: nichts senden, auch wenn beide aktiv melden.
        #expect(MapEmergencyStopPolicy.releaseRoute(
            confirmedFor: .mapConnection,
            current: .controlConnection,
            mapEstopFreshlyActive: true,
            controlEstopFreshlyActive: true
        ) == nil)
        // Veralteter Zustand (nicht mehr frisch aktiv): nichts senden.
        #expect(MapEmergencyStopPolicy.releaseRoute(
            confirmedFor: .controlConnection,
            current: .controlConnection,
            mapEstopFreshlyActive: true,
            controlEstopFreshlyActive: false
        ) == nil)
    }

    @Test
    func mapEmergencyStopReceiverIsForgottenOnlyAfterASilentNewConnection() {
        let opened = Date(timeIntervalSinceReferenceDate: 9_000)
        #expect(MapEmergencyStopPolicy.receiverForgetInterval == 5)
        #expect(!MapEmergencyStopPolicy.shouldForgetReceiver(
            receiverSeen: true, receiverOnConnection: false,
            connectionOpenedAt: opened, now: opened.addingTimeInterval(4.9)
        ))
        #expect(MapEmergencyStopPolicy.shouldForgetReceiver(
            receiverSeen: true, receiverOnConnection: false,
            connectionOpenedAt: opened, now: opened.addingTimeInterval(5)
        ))
        // Ohne Verbindung bleibt er (gesperrter NOT-AUS „keine Verbindung“).
        #expect(!MapEmergencyStopPolicy.shouldForgetReceiver(
            receiverSeen: true, receiverOnConnection: false,
            connectionOpenedAt: nil, now: opened.addingTimeInterval(60)
        ))
        #expect(!MapEmergencyStopPolicy.shouldForgetReceiver(
            receiverSeen: true, receiverOnConnection: true,
            connectionOpenedAt: opened, now: opened.addingTimeInterval(60)
        ))
        #expect(!MapEmergencyStopPolicy.shouldForgetReceiver(
            receiverSeen: false, receiverOnConnection: false,
            connectionOpenedAt: opened, now: opened.addingTimeInterval(60)
        ))
    }

    @Test
    func mapEmergencyStopSendsOnlyWithReceiverAndNeverReleasesUnknownState() {
        #expect(MapEmergencyStopPolicy.canSend(connectionUp: true, receiverOnConnection: true))
        #expect(!MapEmergencyStopPolicy.canSend(connectionUp: true, receiverOnConnection: false))
        #expect(!MapEmergencyStopPolicy.canSend(connectionUp: false, receiverOnConnection: true))
        #expect(MapEmergencyStopPolicy.estopMaximumAge == 2.5)
        #expect(MapEmergencyStopPolicy.requestConfirmationTimeout == 2.5)

        // Dieselbe Regel wie im Reiter „Steuerung“: Auslösen immer,
        // Freigeben nur bei frisch gemeldetem aktivem NOT-AUS.
        #expect(EstopRequestPolicy.allows(requestedActive: true, telemetryIsFresh: false, currentActive: nil))
        #expect(EstopRequestPolicy.allows(requestedActive: false, telemetryIsFresh: true, currentActive: true))
        #expect(!EstopRequestPolicy.allows(requestedActive: false, telemetryIsFresh: false, currentActive: true))
        #expect(!EstopRequestPolicy.allows(requestedActive: false, telemetryIsFresh: true, currentActive: nil))
        #expect(!EstopRequestPolicy.allows(requestedActive: false, telemetryIsFresh: true, currentActive: false))

        #expect(MapEmergencyStopPolicy.status(
            connectionUp: false, receiverOnConnection: true, estopIsFresh: true, estopActive: false
        ) == .offline)
        #expect(MapEmergencyStopPolicy.status(
            connectionUp: true, receiverOnConnection: false, estopIsFresh: false, estopActive: nil
        ) == .waiting)
        #expect(MapEmergencyStopPolicy.status(
            connectionUp: true, receiverOnConnection: true, estopIsFresh: false, estopActive: nil
        ) == .waiting)
        #expect(MapEmergencyStopPolicy.status(
            connectionUp: true, receiverOnConnection: true, estopIsFresh: true, estopActive: true
        ) == .active)
        #expect(MapEmergencyStopPolicy.status(
            connectionUp: true, receiverOnConnection: true, estopIsFresh: true, estopActive: false
        ) == .clear)
        #expect(MapEmergencyStopStatus.offline.text == "Software-Not-Aus offline")
        #expect(MapEmergencyStopStatus.clear.text == "Sicherheitsstatus frei")
    }

    // MARK: Hilfen K-6b

    private func k6bPoseFrame(
        x: Double,
        y: Double,
        yaw: Double,
        frameID: String = "map",
        topic: String = "/robot_map_manager/robot_pose",
        quaternion: (Double, Double, Double, Double)? = nil
    ) throws -> String {
        let q = quaternion ?? (0, 0, sin(yaw / 2), cos(yaw / 2))
        let object: [String: Any] = [
            "op": "publish",
            "topic": topic,
            "msg": [
                "header": [
                    "stamp": ["sec": 123, "nanosec": 456_000_000],
                    "frame_id": frameID
                ],
                "pose": [
                    "position": ["x": x, "y": y, "z": 0.0],
                    "orientation": ["x": q.0, "y": q.1, "z": q.2, "w": q.3]
                ]
            ]
        ]
        let data = try JSONSerialization.data(withJSONObject: object, options: [.sortedKeys])
        return try #require(String(data: data, encoding: .utf8))
    }

    /// 2 m × 2 m, 5 cm, Ursprung (0, 0); alle Zellen frei bis auf `cells`
    /// (Spalte, Zeile, Wert).
    private func k6bGridMap(cells changed: [(Int, Int, Int)] = []) throws -> RobotMapSnapshot {
        var cells = [Int](repeating: 0, count: 40 * 40)
        for (column, row, value) in changed {
            cells[row * 40 + column] = value
        }
        return try RobotMapSnapshot(
            width: 40,
            height: 40,
            resolution: 0.05,
            origin: RobotMapOrigin(
                positionX: 0, positionY: 0, positionZ: 0,
                orientationX: 0, orientationY: 0, orientationZ: 0, orientationW: 1
            ),
            frameID: "map",
            cells: cells
        )
    }

    /// Raum, der über die Karte hinausreicht (für die Kartenrand-Fälle).
    private func k6bRoomPolygon() -> [MapPoint] {
        [
            MapPoint(x: -1, y: -1),
            MapPoint(x: 3, y: -1),
            MapPoint(x: 3, y: 3),
            MapPoint(x: -1, y: 3)
        ]
    }

    private func k6bMissionStatusObject(
        state: String,
        phase: String = "bereit",
        message: String = "Bereit",
        activeCommand: [String: Any] = [:],
        lastRejection: String = "",
        cancelPending: Bool = false,
        progress: Double = 0.0
    ) -> [String: Any] {
        [
            "state": state,
            "phase": phase,
            "message": message,
            "progress": progress,
            "active_command": activeCommand,
            "rooms": ["Testraum"],
            "pick_and_place_rooms": [],
            "targets": [],
            "objects": [],
            "offboard_available": NSNull(),
            "cancel_pending": cancelPending,
            "last_rejection": lastRejection,
            "time": 1_765_000_000.25
        ]
    }

    private func k6bMissionStatus(
        state: String,
        phase: String = "bereit",
        message: String = "Bereit",
        activeCommand: [String: Any] = [:],
        lastRejection: String = "",
        cancelPending: Bool = false,
        progress: Double = 0.0
    ) throws -> MissionStatus {
        let data = try JSONSerialization.data(withJSONObject: k6bMissionStatusObject(
            state: state,
            phase: phase,
            message: message,
            activeCommand: activeCommand,
            lastRejection: lastRejection,
            cancelPending: cancelPending,
            progress: progress
        ))
        let status = try JSONDecoder().decode(MissionStatus.self, from: data)
        #expect(status.isCompleteSnapshot)
        return status
    }

    /// Alles bereit für „Hinfahren“, mit frischem, bestätigtem Punkt von
    /// Amadeus bei (1,5 | 1,5), fern der Fahrziele der Testräume.
    private func k6bSignals() throws -> RoomDriveSignals {
        RoomDriveSignals(
            connectionUp: true,
            estopActive: false,
            estopIsFresh: true,
            localizationReady: true,
            missionStatus: try k6bMissionStatus(state: "idle"),
            missionStatusIsFresh: true,
            driveRequestPending: false,
            cancelRequestPending: false,
            robotPoseMarker: .visible(try barPose(x: 1.5, y: 1.5, yaw: 0), .confirmed)
        )
    }
}

// MARK: - Kartenleiste unter der Karte (nach K-6b, 08.12.2026)
//
// Alle Zahlen sind synthetische Testwerte, keine Koordinaten der Wohnung.

extension RobotMapProtocolTests {
    // MARK: Schon am Fahrziel

    @Test
    func alreadyAtGoalUsesTheNav2TolerancesOnlyWithAFreshConfirmedPose() throws {
        #expect(RoomDrivePolicy.goalToleranceXYMeters == 0.15)
        #expect(RoomDrivePolicy.goalToleranceYawRadians == 0.40)
        let goal = SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: 0.3)
        func atGoal(
            _ x: Double,
            _ y: Double,
            _ yaw: Double,
            _ confirmation: RobotPoseConfirmation = .confirmed,
            goal other: SemanticNavigationGoal? = nil
        ) throws -> Bool {
            RoomDrivePolicy.isAlreadyAtGoal(
                robotPose: .visible(try barPose(x: x, y: y, yaw: yaw), confirmation),
                goal: other ?? goal
            )
        }

        // Abstand: höchstens 15 cm (euklidisch).
        #expect(try atGoal(1.0, 1.0, 0.3))
        #expect(try atGoal(1.149, 1.0, 0.3))
        #expect(try atGoal(1.0, 0.851, 0.3))
        #expect(try atGoal(1.1, 1.1, 0.3))
        #expect(try !atGoal(1.151, 1.0, 0.3))
        #expect(try !atGoal(1.0, 0.849, 0.3))
        #expect(try !atGoal(1.11, 1.11, 0.3))
        // Blickrichtung: höchstens 0,40 rad daneben, nach beiden Seiten.
        #expect(try atGoal(1.0, 1.0, 0.3 + 0.39))
        #expect(try atGoal(1.0, 1.0, 0.3 - 0.39))
        #expect(try !atGoal(1.0, 1.0, 0.3 + 0.41))
        #expect(try !atGoal(1.0, 1.0, 0.3 - 0.41))
        // Über ±π hinweg zählt der kürzere Winkel: +3,0 und -3,0 liegen
        // 0,28 rad auseinander, +3,0 und -2,9 0,38 rad, +3,0 und -2,8 0,48 rad.
        let backward = SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: 3.0)
        #expect(try atGoal(1.0, 1.0, -3.0, goal: backward))
        #expect(try atGoal(1.0, 1.0, -2.9, goal: backward))
        #expect(try !atGoal(1.0, 1.0, -2.8, goal: backward))
        #expect(try atGoal(1.0, 1.0, .pi, goal: SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: -.pi)))
        #expect(try atGoal(1.0, 1.0, -3.1, goal: SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: 3.1)))
        // Ziel mit Blickrichtung außerhalb von [-π, π]: gleich gerechnet.
        #expect(try atGoal(1.0, 1.0, 0.3, goal: SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: 0.3 + 2 * .pi)))

        // Nur mit frischer, bestätigter Position.
        #expect(try !atGoal(1.0, 1.0, 0.3, .notConfirmed))
        #expect(try !atGoal(1.0, 1.0, 0.3, .unknown))
        #expect(!RoomDrivePolicy.isAlreadyAtGoal(robotPose: .hidden, goal: goal))
        #expect(!RoomDrivePolicy.isAlreadyAtGoal(robotPose: .outsideMap(.confirmed), goal: goal))
        // Veraltete Position (älter als 1,5 s): kein Punkt, also nicht am Ziel.
        let now = Date(timeIntervalSinceReferenceDate: 7_000)
        let stale = RobotLiveSignalPolicy.markerState(
            pose: try barPose(x: 1.0, y: 1.0, yaw: 0.3),
            poseReceivedAt: now.addingTimeInterval(-1.6),
            map: try k6bGridMap(),
            mapIsLive: true,
            localizationReady: true,
            localizationReadyReceivedAt: now.addingTimeInterval(-0.1),
            now: now
        )
        #expect(stale == .hidden)
        #expect(!RoomDrivePolicy.isAlreadyAtGoal(robotPose: stale, goal: goal))
        // Dieselbe Position frisch: am Ziel.
        let fresh = RobotLiveSignalPolicy.markerState(
            pose: try barPose(x: 1.0, y: 1.0, yaw: 0.3),
            poseReceivedAt: now.addingTimeInterval(-0.2),
            map: try k6bGridMap(),
            mapIsLive: true,
            localizationReady: true,
            localizationReadyReceivedAt: now.addingTimeInterval(-0.1),
            now: now
        )
        #expect(RoomDrivePolicy.isAlreadyAtGoal(robotPose: fresh, goal: goal))
        // Ungültiges Ziel: nie.
        #expect(try !atGoal(1.0, 1.0, 0.3, goal: SemanticNavigationGoal(x: .nan, y: 1.0, yaw: 0.3)))
        #expect(try !atGoal(1.0, 1.0, 0.3, goal: SemanticNavigationGoal(x: 1.0, y: 1.0, yaw: .infinity)))
    }

    @Test
    func alreadyAtGoalBlocksDrivingLastAndOnlyForThatRoom() throws {
        let map = try policyMap()
        let room = try policyRoom()
        let reason = "Amadeus steht schon am Fahrziel von „Testraum“."
        var signals = try k6bSignals()
        // Frischer, bestätigter Punkt fern vom Ziel: fahrbar.
        #expect(RoomDrivePolicy.canDrive(signals, to: room, map: map))
        // Ohne frischen Punkt ist „schon am Ziel“ nicht prüfbar: gesperrt
        // (fail-closed), nie „fahrbar“ (K-6b: veraltete Position, Ziel genau
        // dort, Nav2 meldete sofort „erreicht“).
        var hidden = signals
        hidden.robotPoseMarker = .hidden
        #expect(RoomDrivePolicy.alreadyAtGoalReason(for: room, robotPose: .hidden) == nil)
        #expect(RoomDrivePolicy.blockingReason(hidden, room: room, map: map) ==
            "Keine aktuelle Position von Amadeus.")
        #expect(!RoomDrivePolicy.canDrive(hidden, to: room, map: map))

        // 7 cm neben dem Ziel (3 | 3 | 0), 0,1 rad gedreht, Standort bestätigt.
        signals.robotPoseMarker = .visible(try barPose(x: 3.05, y: 2.95, yaw: 0.1), .confirmed)
        #expect(RoomDrivePolicy.alreadyAtGoalReason(for: room, robotPose: signals.robotPoseMarker) == reason)
        #expect(RoomDrivePolicy.blockingReason(signals, room: room, map: map) == reason)
        #expect(!RoomDrivePolicy.canDrive(signals, to: room, map: map))
        // Ohne Raumbezug bleibt „Hinfahren“ frei.
        #expect(RoomDrivePolicy.blockingReason(signals) == nil)

        // Allgemeine Gründe und ein ungültiges gespeichertes Ziel kommen zuerst.
        var estop = signals
        estop.estopActive = true
        #expect(RoomDrivePolicy.blockingReason(estop, room: room, map: map) == "NOT-AUS ist aktiv.")
        var unconfirmed = signals
        unconfirmed.localizationReady = false
        #expect(RoomDrivePolicy.blockingReason(unconfirmed, room: room, map: map) == "Standort nicht bestätigt.")
        #expect(RoomDrivePolicy.blockingReason(signals, room: room, map: nil) == "Keine aktuelle Karte.")

        // Ein anderer Raum mit Ziel woanders bleibt fahrbar.
        let other = try SemanticRoom(
            id: "room-andere",
            name: "Andere",
            color: nil,
            polygon: [
                MapPoint(x: 6, y: 6), MapPoint(x: 9, y: 6),
                MapPoint(x: 9, y: 9), MapPoint(x: 6, y: 9)
            ],
            navigationGoal: SemanticNavigationGoal(x: 7.5, y: 7.5, yaw: 0)
        )
        #expect(RoomDrivePolicy.alreadyAtGoalReason(for: other, robotPose: signals.robotPoseMarker) == nil)
        #expect(RoomDrivePolicy.canDrive(signals, to: other, map: map))
        // Raum ohne Fahrziel: dessen eigener Grund, nie „schon am Ziel“.
        let withoutGoal = try SemanticRoom(
            id: "room-ohne-ziel", name: "Flur", color: nil, polygon: room.polygon
        )
        #expect(RoomDrivePolicy.alreadyAtGoalReason(for: withoutGoal, robotPose: signals.robotPoseMarker) == nil)
        #expect(RoomDrivePolicy.blockingReason(signals, room: withoutGoal, map: map) == "„Flur“ hat kein Fahrziel.")
        // Standort nur unbestätigt: nicht „schon am Ziel“, aber gesperrt,
        // weil der Punkt nicht bestätigt ist.
        signals.robotPoseMarker = .visible(try barPose(x: 3.05, y: 2.95, yaw: 0.1), .unknown)
        #expect(RoomDrivePolicy.alreadyAtGoalReason(for: room, robotPose: signals.robotPoseMarker) == nil)
        #expect(RoomDrivePolicy.blockingReason(signals, room: room, map: map) == "Standort nicht bestätigt.")
    }

    // Liest die YAML-Dateien der Arbeitskopie über #filePath. Das geht unter
    // `swift test`, auf dem Mac und im iOS-Simulator (er sieht das Dateisystem
    // des Macs), nicht auf einem echten iPhone: Dort fehlt die Arbeitskopie,
    // also läuft der Test dort nicht mit. Überall sonst schlägt er fehl, wenn
    // die Datei nicht gefunden wird (kein stilles Überspringen).
    #if !os(iOS) || targetEnvironment(simulator)
    @Test
    func goalTolerancesMatchTheNav2ProfileOfTheRoomDrive() throws {
        let root = try #require(
            barRepositoryRoot(),
            "Arbeitskopie mit src/robot_navigation/config/nav2_params_real.yaml nicht gefunden"
        )
        let real = try String(
            contentsOf: root.appendingPathComponent("src/robot_navigation/config/nav2_params_real.yaml"),
            encoding: .utf8
        )
        let checker = try #require(
            barYAMLBlock(named: "general_goal_checker", in: real),
            "general_goal_checker nicht genau einmal in nav2_params_real.yaml"
        )
        #expect(checker["plugin"] == "\"nav2_controller::SimpleGoalChecker\"")
        let xy = try #require(checker["xy_goal_tolerance"].flatMap(Double.init))
        let yaw = try #require(checker["yaw_goal_tolerance"].flatMap(Double.init))
        #expect(xy == RoomDrivePolicy.goalToleranceXYMeters)
        #expect(yaw == RoomDrivePolicy.goalToleranceYawRadians)
        // Die Raumfahrt lädt danach nav2_raumfahrt.yaml; sie ändert die
        // Toleranzen nicht.
        let overlay = try String(
            contentsOf: root.appendingPathComponent("src/robot_bringup/config/nav2_raumfahrt.yaml"),
            encoding: .utf8
        )
        #expect(!overlay.contains("goal_checker"))
        #expect(!overlay.contains("goal_tolerance"))
    }
    #endif

    // MARK: Ende einer Raumfahrt

    @Test
    func roomDriveOutcomeTrackerReportsEachEndOnce() throws {
        let start = Date(timeIntervalSinceReferenceDate: 20_000)
        let toLabor: [String: Any] = ["type": "go_to_room", "room": "Labor", "room_id": "room-labor"]
        let toFlur: [String: Any] = ["type": "go_to_room", "room": "Flur", "room_id": "room-flur"]
        var tracker = RoomDriveOutcomeTracker()
        var tick = 0.0
        func observe(_ status: MissionStatus) -> RoomDriveOutcome? {
            tick += 1
            return tracker.observe(status, at: start.addingTimeInterval(tick))
        }

        // Der erste Status einer Verbindung meldet nie ein Ende.
        #expect(observe(try k6bMissionStatus(state: "success", activeCommand: toLabor)) == nil)
        #expect(observe(try k6bMissionStatus(state: "idle")) == nil)
        #expect(observe(try k6bMissionStatus(state: "running", activeCommand: toLabor)) == nil)
        #expect(observe(try k6bMissionStatus(
            state: "running", phase: "fahre_zum_raum", message: "Noch 1.20 m bis zum Raumziel.", activeCommand: toLabor
        )) == nil)
        // running -> success: genau einmal, mit Zeit und Meldung.
        let arrived = observe(try k6bMissionStatus(
            state: "success", phase: "angekommen", message: " Raumziel erreicht. ", activeCommand: toLabor
        ))
        #expect(arrived == RoomDriveOutcome(
            roomName: "Labor",
            roomID: "room-labor",
            result: .arrived,
            message: "Raumziel erreicht.",
            finishedAt: start.addingTimeInterval(5)
        ))
        #expect(arrived?.text == "Angekommen in „Labor“")
        // Derselbe Status wiederholt (alle 0,2 s): nichts Neues.
        #expect(observe(try k6bMissionStatus(state: "success", phase: "angekommen", activeCommand: toLabor)) == nil)
        #expect(observe(try k6bMissionStatus(state: "success", phase: "angekommen", activeCommand: toLabor)) == nil)

        // running -> canceled (NOT-AUS) und running -> failed.
        #expect(observe(try k6bMissionStatus(state: "running", activeCommand: toLabor)) == nil)
        let canceled = observe(try k6bMissionStatus(
            state: "canceled", phase: "abgebrochen", message: "NOT-AUS: Raumfahrt beendet.", activeCommand: toLabor
        ))
        #expect(canceled?.result == .canceled)
        #expect(canceled?.text == "Fahrt beendet: NOT-AUS: Raumfahrt beendet.")
        #expect(observe(try k6bMissionStatus(state: "running", activeCommand: toLabor)) == nil)
        let failed = observe(try k6bMissionStatus(
            state: "failed", phase: "fehler", message: "Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).",
            activeCommand: toLabor
        ))
        #expect(failed?.result == .failed)
        #expect(failed?.text == "Fahrt fehlgeschlagen: Nav2-Raumfahrt fehlgeschlagen (Action-Status 6).")

        // Andere Aufträge zählen nie.
        let explore: [String: Any] = ["type": "explore"]
        #expect(observe(try k6bMissionStatus(state: "running", activeCommand: explore)) == nil)
        #expect(observe(try k6bMissionStatus(state: "success", activeCommand: explore)) == nil)
        #expect(observe(try k6bMissionStatus(state: "failed", activeCommand: explore)) == nil)

        // Ein kurzes running, das die App nicht sah: idle -> success zählt.
        #expect(observe(try k6bMissionStatus(state: "idle", activeCommand: toLabor)) == nil)
        #expect(observe(try k6bMissionStatus(state: "success", activeCommand: toLabor))?.result == .arrived)
        // Ende einer anderen Fahrt direkt danach: auch.
        let flur = observe(try k6bMissionStatus(state: "success", activeCommand: toFlur))
        #expect(flur?.roomName == "Flur" && flur?.roomID == "room-flur")
        // Raumauftrag aus dem Reiter „Steuerung“ (ohne room_id) und ohne Namen.
        #expect(observe(try k6bMissionStatus(state: "running", activeCommand: ["type": "go_to_room", "room": "Küche"])) == nil)
        let control = observe(try k6bMissionStatus(state: "success", activeCommand: ["type": "go_to_room", "room": "Küche"]))
        #expect(control?.roomName == "Küche" && control?.roomID == nil)
        #expect(observe(try k6bMissionStatus(state: "running", activeCommand: ["type": "go_to_room"])) == nil)
        let unnamed = observe(try k6bMissionStatus(state: "failed", message: "", activeCommand: ["type": "go_to_room"]))
        #expect(unnamed?.roomName == "Raum")
        #expect(unnamed?.text == "Fahrt fehlgeschlagen")
        #expect(RoomDriveOutcome(
            roomName: "Labor", roomID: nil, result: .canceled, message: "", finishedAt: start
        ).text == "Fahrt beendet")

        // Ein neuer Verfolger (neue Verbindung) meldet nichts aus dem ersten Status.
        var fresh = RoomDriveOutcomeTracker()
        let first = fresh.observe(try k6bMissionStatus(state: "canceled", activeCommand: toLabor), at: start)
        #expect(first == nil)
    }

    // MARK: Rückmeldung zum Speichern

    @Test
    func writeFeedbackFollowsTheWriteStateOnce() throws {
        let start = Date(timeIntervalSinceReferenceDate: 30_000)
        let later = start.addingTimeInterval(1.5)

        let saving = MapWriteFeedback.afterRequest(
            kind: .setGoal, roomName: "Labor", observation: .pending, now: start
        )
        #expect(saving.phase == .saving && saving.isSaving && saving.resultAt == nil)
        #expect(MapWriteFeedback.afterRequest(
            kind: .setGoal, roomName: "Labor", observation: .failed("Kartenbindung ungültig."), now: start
        ).phase == .failed(reason: "Kartenbindung ungültig.", at: start))
        #expect(MapWriteFeedback.afterRequest(
            kind: .setGoal, roomName: "Labor", observation: .unknown("Verbindung beendet."), now: start
        ).phase == .unknown(reason: "Verbindung beendet.", at: start))
        // Nichts gesendet und kein Grund bekannt: trotzdem nie still.
        for observation in [MapWriteObservation.idle, .succeeded] {
            #expect(MapWriteFeedback.afterRequest(
                kind: .removeGoal, roomName: "Labor", observation: observation, now: start
            ).phase == .failed(reason: MapWriteFeedback.notSentReason, at: start))
        }

        // Aus „wird gespeichert“: Ergebnis mit der Zeit des Wechsels.
        #expect(saving.observing(.pending, now: later) == saving)
        let succeeded = saving.observing(.succeeded, now: later)
        #expect(succeeded?.phase == .succeeded(at: later))
        #expect(succeeded?.resultAt == later)
        #expect(saving.observing(.failed("Abgelehnt."), now: later)?.phase == .failed(reason: "Abgelehnt.", at: later))
        #expect(saving.observing(.unknown("Zeitgrenze."), now: later)?.phase == .unknown(reason: "Zeitgrenze.", at: later))
        // „Erneut“ verwirft die offene Anfrage: keine Behauptung.
        #expect(saving.observing(.idle, now: later) == nil)
        // Ein Ergebnis bleibt, wie es ist (keine zweite Meldung, gleiche Zeit).
        let done = try #require(succeeded)
        let muchLater = later.addingTimeInterval(9)
        for observation in [MapWriteObservation.idle, .pending, .succeeded, .failed("x"), .unknown("y")] {
            #expect(done.observing(observation, now: muchLater) == done)
        }
        let failed = MapWriteFeedback.failed(kind: .saveRoom, roomName: "Küche", reason: "Name fehlt.", now: start)
        #expect(failed.observing(.succeeded, now: later) == failed)
    }

    @Test
    func writeFeedbackTextsNameRoomKindAndReason() {
        let at = Date(timeIntervalSinceReferenceDate: 31_000)
        func text(_ kind: MapWriteFeedback.Kind, _ phase: MapWriteFeedback.Phase) -> String {
            MapWriteFeedback(kind: kind, roomName: "Labor", phase: phase).text
        }
        #expect(text(.setGoal, .saving) == "Fahrziel für „Labor“ wird gespeichert …")
        #expect(text(.setGoal, .succeeded(at: at)) == "Fahrziel für „Labor“ gespeichert")
        #expect(text(.setGoal, .failed(reason: "Zu nah an Wand oder Möbel (mindestens 60 cm frei)", at: at)) ==
            "Fahrziel nicht gespeichert: Zu nah an Wand oder Möbel (mindestens 60 cm frei)")
        #expect(text(.setGoal, .unknown(reason: "Keine Bestätigung.", at: at)) ==
            "Fahrziel für „Labor“: Ergebnis unbekannt – Keine Bestätigung.")
        #expect(text(.removeGoal, .saving) == "Fahrziel von „Labor“ wird entfernt …")
        #expect(text(.removeGoal, .succeeded(at: at)) == "Fahrziel von „Labor“ entfernt")
        #expect(text(.removeGoal, .failed(reason: "Abgelehnt.", at: at)) == "Fahrziel nicht entfernt: Abgelehnt.")
        #expect(text(.removeGoal, .unknown(reason: "Keine Bestätigung.", at: at)) ==
            "Fahrziel von „Labor“ entfernen: Ergebnis unbekannt – Keine Bestätigung.")
        #expect(text(.saveRoom, .saving) == "Raum „Labor“ wird gespeichert …")
        #expect(text(.saveRoom, .succeeded(at: at)) == "Raum „Labor“ gespeichert")
        #expect(text(.saveRoom, .failed(reason: "Abgelehnt.", at: at)) == "Raum nicht gespeichert: Abgelehnt.")
        #expect(text(.saveRoom, .unknown(reason: "Keine Bestätigung.", at: at)) ==
            "Raum „Labor“: Ergebnis unbekannt – Keine Bestätigung.")
    }

    // MARK: Was die Kartenleiste zeigt

    @Test
    func mapActionBarFollowsTheFixedPriorityOrder() throws {
        let now = Date(timeIntervalSinceReferenceDate: 40_000)
        let room = try policyRoom()
        let active: [String: Any] = ["type": "go_to_room", "room": "Testraum", "room_id": "room-policy"]
        let outcome = RoomDriveOutcome(
            roomName: "Flur", roomID: "room-flur", result: .arrived,
            message: "Raumziel erreicht.", finishedAt: now.addingTimeInterval(-2)
        )
        let saving = MapWriteFeedback.afterRequest(
            kind: .setGoal, roomName: "Testraum", observation: .pending, now: now.addingTimeInterval(-1)
        )
        let problem = MapDriveRequestNotice.problem("Abgelehnt: Raum unbekannt", at: now.addingTimeInterval(-1))
        var input = MapActionBarInput(now: now)
        input.roomDriveMode = true
        input.missionStatus = try k6bMissionStatus(
            state: "running", phase: "fahre_zum_raum", message: "Noch 1.20 m bis zum Raumziel.",
            activeCommand: active, progress: 0.4
        )
        input.missionStatusIsFresh = true
        input.canCancelDrive = true
        input.driveRequest = .waiting(MapDriveRequestNotice.waitingText(driveTo: "Küche"))
        input.driveOutcome = outcome
        input.writeFeedback = saving
        input.editor = .choosingGoal(roomName: "Testraum", isNewRoom: false, pointChosen: false)
        input.selectedRoom = room

        // a. Fahrt läuft – vor allem anderen.
        guard case .driving = MapActionBarPolicy.content(input) else {
            Issue.record("Erwartet: laufende Fahrt, war \(MapActionBarPolicy.content(input))")
            return
        }
        // Danach die eigene Fahrt-Anfrage (offen), dann ihr Problem.
        input.missionStatus = try k6bMissionStatus(state: "idle")
        #expect(MapActionBarPolicy.content(input) == .driveRequest(
            .waiting("„Hinfahren: Küche“ gesendet – warte auf Bestätigung …")
        ))
        input.driveRequest = problem
        #expect(MapActionBarPolicy.content(input) == .driveRequest(problem))
        // b. Fahrt eben beendet.
        input.driveRequest = nil
        #expect(MapActionBarPolicy.content(input) == .driveFinished(outcome))
        // c. Speichern läuft.
        input.driveOutcome = nil
        #expect(MapActionBarPolicy.content(input) == .writing(saving))
        // d. Ergebnis des Speicherns.
        let saved = try #require(saving.observing(.succeeded, now: now))
        input.writeFeedback = saved
        #expect(MapActionBarPolicy.content(input) == .writeResult(saved))
        // e. Raumeditor.
        input.writeFeedback = nil
        #expect(MapActionBarPolicy.content(input) == .choosingGoal(MapActionBarGoalChoice(
            roomName: "Testraum", isNewRoom: false, pointChosen: false, error: nil, editBlockedReason: nil
        )))
        // f. Angetippter Raum.
        input.editor = .none
        #expect(MapActionBarPolicy.content(input) == .room(MapActionBarRoom(
            roomID: "room-policy", roomName: "Testraum", goal: .stored,
            goalChoicesOpen: false, editBlockedReason: nil, drive: .ready
        )))
        // g. Hinweis.
        input.selectedRoom = nil
        #expect(MapActionBarPolicy.content(input) == .hint(MapActionBarPolicy.hintRoomDrive))
    }

    @Test
    func mapActionBarShowsTheRunningDriveWithProgressCancelAndStaleNote() throws {
        let now = Date(timeIntervalSinceReferenceDate: 41_000)
        let active: [String: Any] = ["type": "go_to_room", "room": "Labor", "room_id": "room-labor"]
        func drive(
            message: String = "Noch 1.20 m bis zum Raumziel.",
            progress: Double = 0.4,
            fresh: Bool = true,
            canCancel: Bool = true,
            cancelSent: Bool = false,
            cancelPending: Bool = false,
            request: MapDriveRequestNotice? = nil,
            command: [String: Any]? = nil
        ) throws -> MapActionBarContent {
            var input = MapActionBarInput(now: now)
            input.roomDriveMode = true
            input.missionStatus = try k6bMissionStatus(
                state: "running", phase: "fahre_zum_raum", message: message,
                activeCommand: command ?? active, cancelPending: cancelPending, progress: progress
            )
            input.missionStatusIsFresh = fresh
            input.canCancelDrive = canCancel
            input.cancelRequestPending = cancelSent
            input.driveRequest = request
            return MapActionBarPolicy.content(input)
        }
        func expected(
            room: String = "Labor",
            message: String = "Noch 1.20 m bis zum Raumziel.",
            progress: Double? = 0.4,
            stale: Bool = false,
            canCancel: Bool = true,
            cancel: MapActionBarDrive.Cancel = .none,
            problem: String? = nil
        ) -> MapActionBarContent {
            .driving(MapActionBarDrive(
                roomName: room, message: message, progress: progress, isStale: stale,
                canCancel: canCancel, cancel: cancel, requestProblem: problem
            ))
        }

        #expect(try drive() == expected())
        if case let .driving(value) = try drive() {
            #expect(value.title == "Fährt zu „Labor“ – Noch 1.20 m bis zum Raumziel.")
            #expect(value.cancelNote == nil)
        }
        // Fortschritt 0: Balken ohne Wert; über 1: höchstens 1.
        #expect(try drive(progress: 0) == expected(progress: nil))
        #expect(try drive(progress: 1.5) == expected(progress: 1))
        // Ohne Meldung nur der Raum.
        if case let .driving(value) = try drive(message: "  ") {
            #expect(value.title == "Fährt zu „Labor“")
        } else {
            Issue.record("Erwartet: laufende Fahrt")
        }
        // Veralteter Status: dieselbe Zeile mit Hinweis, kein Balken; Abbrechen bleibt.
        #expect(try drive(fresh: false) == expected(progress: nil, stale: true))
        #expect(MapActionBarDrive.staleNote == "Kein aktueller Status – ob Amadeus noch fährt, ist unbekannt.")
        // Abbruch gesendet bzw. vom Roboter gemeldet.
        let sent = try drive(canCancel: false, cancelSent: true)
        #expect(sent == expected(canCancel: false, cancel: .sent))
        if case let .driving(value) = sent {
            #expect(value.cancelNote == "Abbruch gesendet – warte auf Bestätigung …")
        }
        let accepted = try drive(canCancel: false, cancelSent: true, cancelPending: true)
        #expect(accepted == expected(canCancel: false, cancel: .accepted))
        if case let .driving(value) = accepted {
            #expect(value.cancelNote == "Abbruch angenommen – Amadeus hält an …")
        }
        // Problem der eigenen Anfrage während der Fahrt: 10 s in derselben Zeile.
        let rejected = MapDriveRequestNotice.problem("Abgelehnt: Abbruch wurde bereits angefordert", at: now.addingTimeInterval(-3))
        #expect(try drive(request: rejected) == expected(problem: "Abgelehnt: Abbruch wurde bereits angefordert"))
        let old = MapDriveRequestNotice.problem("Abgelehnt: alt", at: now.addingTimeInterval(-11))
        #expect(try drive(request: old) == expected())
        // Raumauftrag ohne Namen.
        #expect(try drive(command: ["type": "go_to_room"]) == expected(room: "Raum"))
        // Andere Aufträge sind keine Raumfahrt.
        #expect(try drive(command: ["type": "explore"]) == .hint(MapActionBarPolicy.hintRoomDrive))
    }

    @Test
    func mapActionBarNoticesExpireAfterTheirWindowOrTheNextAction() throws {
        let at = Date(timeIntervalSinceReferenceDate: 42_000)
        #expect(MapActionBarPolicy.driveNoticeSeconds == 10)
        #expect(MapActionBarPolicy.writeResultSeconds == 5)
        #expect(MapActionBarPolicy.isShowing(noticeAt: at, for: 5, now: at, dismissedAt: nil))
        #expect(MapActionBarPolicy.isShowing(noticeAt: at, for: 5, now: at.addingTimeInterval(5), dismissedAt: nil))
        #expect(!MapActionBarPolicy.isShowing(noticeAt: at, for: 5, now: at.addingTimeInterval(5.01), dismissedAt: nil))
        // Eine Handlung davor oder im selben Augenblick blendet nichts aus,
        // eine Handlung danach schon.
        #expect(MapActionBarPolicy.isShowing(noticeAt: at, for: 5, now: at, dismissedAt: at.addingTimeInterval(-1)))
        #expect(MapActionBarPolicy.isShowing(noticeAt: at, for: 5, now: at, dismissedAt: at))
        #expect(!MapActionBarPolicy.isShowing(noticeAt: at, for: 5, now: at.addingTimeInterval(1), dismissedAt: at.addingTimeInterval(0.5)))

        let room = try policyRoom()
        func content(
            after seconds: TimeInterval,
            dismissed: TimeInterval? = nil,
            outcome: RoomDriveOutcome? = nil,
            feedback: MapWriteFeedback? = nil,
            request: MapDriveRequestNotice? = nil
        ) -> MapActionBarContent {
            var input = MapActionBarInput(now: at.addingTimeInterval(seconds))
            input.driveOutcome = outcome
            input.writeFeedback = feedback
            input.driveRequest = request
            input.noticesDismissedAt = dismissed.map { at.addingTimeInterval($0) }
            input.selectedRoom = room
            return MapActionBarPolicy.content(input)
        }
        let roomContent = MapActionBarContent.room(MapActionBarRoom(
            roomID: "room-policy", roomName: "Testraum", goal: .stored,
            goalChoicesOpen: false, editBlockedReason: nil, drive: .notOffered
        ))

        // b. Fahrtende: 10 s.
        let outcome = RoomDriveOutcome(
            roomName: "Testraum", roomID: "room-policy", result: .arrived, message: "", finishedAt: at
        )
        #expect(content(after: 0, outcome: outcome) == .driveFinished(outcome))
        #expect(content(after: 10, outcome: outcome) == .driveFinished(outcome))
        #expect(content(after: 10.01, outcome: outcome) == roomContent)
        #expect(content(after: 3, dismissed: -2, outcome: outcome) == .driveFinished(outcome))
        #expect(content(after: 3, dismissed: 2, outcome: outcome) == roomContent)

        // d. Ergebnis des Speicherns: 5 s.
        let saved = MapWriteFeedback(kind: .setGoal, roomName: "Testraum", phase: .succeeded(at: at))
        #expect(content(after: 5, feedback: saved) == .writeResult(saved))
        #expect(content(after: 5.01, feedback: saved) == roomContent)
        #expect(content(after: 1, dismissed: 0.5, feedback: saved) == roomContent)
        let notSaved = MapWriteFeedback(
            kind: .setGoal, roomName: "Testraum", phase: .failed(reason: "Abgelehnt.", at: at)
        )
        #expect(content(after: 4.9, feedback: notSaved) == .writeResult(notSaved))
        #expect(content(after: 5.01, feedback: notSaved) == roomContent)
        // c. Speichern läuft ohne Frist und ohne Ausblenden.
        let saving = MapWriteFeedback(kind: .setGoal, roomName: "Testraum", phase: .saving)
        #expect(content(after: 100, dismissed: 50, feedback: saving) == .writing(saving))

        // Problem der eigenen Fahrt-Anfrage: 10 s; offene Anfrage ohne Frist.
        let problem = MapDriveRequestNotice.problem("Nicht gesendet: NOT-AUS ist aktiv.", at: at)
        #expect(content(after: 10, request: problem) == .driveRequest(problem))
        #expect(content(after: 10.01, request: problem) == roomContent)
        #expect(content(after: 2, dismissed: 1, request: problem) == roomContent)
        let waiting = MapDriveRequestNotice.waiting(MapDriveRequestNotice.cancelWaitingText)
        #expect(content(after: 100, dismissed: 50, request: waiting) == .driveRequest(waiting))
    }

    @Test
    func mapActionBarRoomOffersDrivingOnlyInRoomDriveModeWithAUsableGoal() throws {
        let now = Date(timeIntervalSinceReferenceDate: 43_000)
        let room = try policyRoom()
        let flur = try SemanticRoom(id: "room-flur", name: "Flur", color: nil, polygon: room.polygon)
        func content(
            _ selected: SemanticRoom,
            driveMode: Bool = true,
            issue: String? = nil,
            blocked: String? = nil,
            choicesOpen: Bool = false,
            editBlocked: String? = nil
        ) -> MapActionBarContent {
            var input = MapActionBarInput(now: now)
            input.roomDriveMode = driveMode
            input.selectedRoom = selected
            input.selectedRoomGoalIssue = issue
            input.selectedRoomDriveBlockingReason = blocked
            input.goalChoicesOpen = choicesOpen
            input.roomEditBlockedReason = editBlocked
            return MapActionBarPolicy.content(input)
        }
        func bar(_ content: MapActionBarContent) throws -> MapActionBarRoom {
            guard case let .room(value) = content else {
                throw BarTestError.unexpected("\(content)")
            }
            return value
        }

        let ready = try bar(content(room))
        #expect(ready.drive == .ready)
        #expect(ready.title == "„Testraum“ · Fahrziel hinterlegt")
        #expect(ready.goalChoicesTitle == "Fahrziel für „Testraum“ setzen")
        let atGoal = "Amadeus steht schon am Fahrziel von „Testraum“."
        #expect(try bar(content(room, blocked: atGoal)).drive == .blocked(atGoal))
        #expect(try bar(content(room, blocked: "NOT-AUS ist aktiv.")).drive == .blocked("NOT-AUS ist aktiv."))
        // Ohne Raumfahrt-Betrieb kein „Hinfahren“.
        #expect(try bar(content(room, driveMode: false)).drive == .notOffered)
        // Gespeichertes Ziel hält die Prüfung nicht: Grund statt „hinterlegt“, kein „Hinfahren“.
        let tooTight = RoomDrivePolicy.storedGoalTooTightReason
        let issue = try bar(content(room, issue: tooTight, blocked: tooTight))
        #expect(issue.goal == .issue(tooTight))
        #expect(issue.drive == .notOffered)
        #expect(issue.title == "„Testraum“ · Fahrziel zu eng (mindestens 60 cm frei) – bitte neu setzen")
        // Kein Fahrziel.
        let none = try bar(content(flur, blocked: "„Flur“ hat kein Fahrziel."))
        #expect(none.goal == .none && none.drive == .notOffered)
        #expect(none.title == "„Flur“ · Kein Fahrziel")
        // Wahl offen und Sperrgrund fürs Bearbeiten werden durchgereicht.
        let open = try bar(content(room, choicesOpen: true, editBlocked: "Die Karte ist nicht live. Raumänderungen bleiben gesperrt."))
        #expect(open.goalChoicesOpen)
        #expect(open.editBlockedReason == "Die Karte ist nicht live. Raumänderungen bleiben gesperrt.")
        #expect(open.roomID == "room-policy" && open.roomName == "Testraum")

        // g. Hinweise ohne Auswahl.
        var input = MapActionBarInput(now: now)
        #expect(MapActionBarPolicy.content(input) == .hint("Raum auf der Karte antippen, um sein Fahrziel zu setzen."))
        input.roomDriveMode = true
        #expect(MapActionBarPolicy.content(input) == .hint("Raum auf der Karte antippen: Fahrziel setzen oder hinfahren."))
        input.hasRooms = false
        #expect(MapActionBarPolicy.content(input) == .hint(MapActionBarPolicy.hintNoRooms))
        // Raumbeschriftung bekannt und leer, aber nicht bearbeitbar.
        input.roomEditBlockedReason = "Der Roboter hat diese semantische Karte nicht zum Bearbeiten freigegeben."
        #expect(MapActionBarPolicy.content(input) == .hint("Noch kein Raum auf dieser Karte."))
        input.roomEditBlockedReason = nil
        // Ein Editorfehler ohne Editor erscheint nicht in der Leiste.
        input.hasRooms = true
        input.editorError = "Alt"
        #expect(MapActionBarPolicy.content(input) == .hint(MapActionBarPolicy.hintRoomDrive))
    }

    @Test
    func mapActionBarEditorStepsShowInstructionCountsAndErrors() throws {
        let now = Date(timeIntervalSinceReferenceDate: 44_000)
        func content(_ editor: MapEditorStep, error: String? = nil, editBlocked: String? = nil) -> MapActionBarContent {
            var input = MapActionBarInput(now: now)
            input.editor = editor
            input.editorError = error
            input.roomEditBlockedReason = editBlocked
            input.selectedRoom = try? policyRoom()
            return MapActionBarPolicy.content(input)
        }

        // Fahrziel wählen: vor dem ersten gültigen Tippen die Anleitung.
        let before = MapActionBarGoalChoice(
            roomName: "Labor", isNewRoom: false, pointChosen: false, error: nil, editBlockedReason: nil
        )
        #expect(content(.choosingGoal(roomName: "Labor", isNewRoom: false, pointChosen: false)) == .choosingGoal(before))
        #expect(before.title == "Fahrziel für „Labor“")
        #expect(before.instruction == "Tippe auf die Karte: eine freie Stelle im Raum, mindestens 60 cm Platz ringsum.")
        // Ungültiges Tippen: Grund rot in der Leiste, der Punkt bleibt, wie er war.
        let invalid = "Zu nah an Wand oder Möbel (mindestens 60 cm frei)"
        #expect(content(.choosingGoal(roomName: "Labor", isNewRoom: false, pointChosen: false), error: invalid) ==
            .choosingGoal(MapActionBarGoalChoice(
                roomName: "Labor", isNewRoom: false, pointChosen: false, error: invalid, editBlockedReason: nil
            )))
        let keptPoint = MapActionBarGoalChoice(
            roomName: "Labor", isNewRoom: false, pointChosen: true, error: invalid, editBlockedReason: nil
        )
        #expect(content(.choosingGoal(roomName: "Labor", isNewRoom: false, pointChosen: true), error: invalid) ==
            .choosingGoal(keptPoint))
        #expect(keptPoint.instruction == "Punkt gewählt. Blickrichtung einstellen, dann speichern.")
        // Schritt 3 eines neuen Raums und gesperrtes Speichern.
        #expect(content(
            .choosingGoal(roomName: "Küche", isNewRoom: true, pointChosen: true),
            editBlocked: "Die Karte ist nicht live. Raumänderungen bleiben gesperrt."
        ) == .choosingGoal(MapActionBarGoalChoice(
            roomName: "Küche", isNewRoom: true, pointChosen: true, error: nil,
            editBlockedReason: "Die Karte ist nicht live. Raumänderungen bleiben gesperrt."
        )))

        // Fläche markieren: Anleitung, Zahl der Eckpunkte, Fehler.
        #expect(content(.drawingRoom(pointCount: 0)) == .drawingRoom(MapActionBarDrawing(pointCount: 0, error: nil)))
        let tooClose = "Der neue Eckpunkt liegt zu nah am vorherigen Punkt."
        #expect(content(.drawingRoom(pointCount: 2), error: tooClose) ==
            .drawingRoom(MapActionBarDrawing(pointCount: 2, error: tooClose)))
        #expect(MapActionBarDrawing(pointCount: 0, error: nil).countText == "Noch kein Eckpunkt")
        #expect(MapActionBarDrawing(pointCount: 1, error: nil).countText == "1 Eckpunkt")
        #expect(MapActionBarDrawing(pointCount: 4, error: nil).countText == "4 Eckpunkte")
        #expect(MapActionBarDrawing.title == "Neuer Raum: Fläche markieren")
        #expect(MapActionBarDrawing.instruction.contains("mindestens drei"))
        // „Weiter“ steht jetzt in der Leiste selbst (mit „Abbrechen“ und „Rückgängig“).
        #expect(MapActionBarDrawing.instruction ==
            "Tippe die Ecken des Raums der Reihe nach auf der Karte an, mindestens drei. Danach „Weiter“.")
        // Name oben eingeben.
        #expect(content(.namingRoom) == .namingRoom)
        #expect(MapActionBarPolicy.namingRoomText.contains("oben unter „Räume“"))

        // Kurzname der offenen Bearbeitung (für „pausiert“ während einer Fahrt).
        #expect(MapEditorStep.none.title == nil)
        #expect(MapEditorStep.drawingRoom(pointCount: 2).title == "Neuer Raum")
        #expect(MapEditorStep.namingRoom.title == "Neuer Raum")
        #expect(MapEditorStep.choosingGoal(roomName: "Bad", isNewRoom: true, pointChosen: false).title ==
            "Neuer Raum „Bad“")
        #expect(MapEditorStep.choosingGoal(roomName: "Labor", isNewRoom: false, pointChosen: true).title ==
            "Fahrziel für „Labor“")
    }

    // MARK: Räume während einer Raumfahrt (Gegenprüfung 08.12.2026)

    @Test
    func roomEditingIsLockedWhileARoomDriveRunsIsRequestedOrIsUnknown() throws {
        let toLabor: [String: Any] = ["type": "go_to_room", "room": "Labor", "room_id": "room-labor"]
        func lock(_ status: MissionStatus?, pending: Bool = false, unknown: Bool = false) -> String? {
            RoomDrivePolicy.roomEditLockReason(
                missionStatus: status, driveRequestPending: pending, driveStateUnknown: unknown
            )
        }
        let driving = RoomDrivePolicy.roomEditLockedWhileDrivingReason
        let unknown = RoomDrivePolicy.roomEditLockedUnknownDriveReason
        #expect(driving ==
            "Während einer Raumfahrt sind Räume und Fahrziele gesperrt: Eine Änderung würde die Fahrt abbrechen.")
        #expect(unknown ==
            "Ob Amadeus fährt, ist unbekannt. Räume und Fahrziele bleiben gesperrt, bis wieder ein Status kommt.")

        // Keine Raumfahrt: frei.
        #expect(lock(nil) == nil)
        #expect(lock(try k6bMissionStatus(state: "idle")) == nil)
        for state in ["success", "failed", "canceled"] {
            #expect(lock(try k6bMissionStatus(state: state, activeCommand: toLabor)) == nil)
        }
        // Raumfahrt läuft (der Status trägt keine Frische; auch veraltet
        // gesperrt), auch mit Abbruch unterwegs und aus dem Reiter „Steuerung“.
        #expect(lock(try k6bMissionStatus(state: "running", activeCommand: toLabor)) == driving)
        #expect(lock(try k6bMissionStatus(state: "running", activeCommand: toLabor, cancelPending: true)) == driving)
        #expect(lock(try k6bMissionStatus(
            state: "running", activeCommand: ["type": "go_to_room", "room": "Küche"]
        )) == driving)
        // Andere Aufträge bricht eine Raumänderung nicht ab.
        #expect(lock(try k6bMissionStatus(state: "running", activeCommand: ["type": "explore"])) == nil)
        #expect(lock(try k6bMissionStatus(state: "running")) == nil)
        // Eigene „Hinfahren“-Anfrage offen: gesperrt.
        #expect(lock(try k6bMissionStatus(state: "idle"), pending: true) == driving)
        // Nach einem Verbindungsende unbekannt: gesperrt, mit eigenem Grund.
        #expect(lock(nil, unknown: true) == unknown)
        #expect(lock(try k6bMissionStatus(state: "running", activeCommand: toLabor), unknown: true) == unknown)

        #expect(RoomDrivePolicy.isRunningRoomDrive(try k6bMissionStatus(state: "running", activeCommand: toLabor)))
        #expect(!RoomDrivePolicy.isRunningRoomDrive(try k6bMissionStatus(state: "success", activeCommand: toLabor)))
        #expect(!RoomDrivePolicy.isRunningRoomDrive(nil))
    }

    @Test
    func mapActionBarPausesAnOpenEditorWhileADriveRunsAndOffersToDiscardIt() throws {
        let now = Date(timeIntervalSinceReferenceDate: 45_000)
        let toKitchen: [String: Any] = ["type": "go_to_room", "room": "Küche", "room_id": "room-kueche"]
        var input = MapActionBarInput(now: now)
        input.roomDriveMode = true
        input.missionStatus = try k6bMissionStatus(
            state: "running", phase: "fahre_zum_raum", message: "Noch 2.10 m bis zum Raumziel.",
            activeCommand: toKitchen, progress: 0.4
        )
        input.missionStatusIsFresh = true
        input.canCancelDrive = true
        input.roomEditBlockedReason = RoomDrivePolicy.roomEditLockedWhileDrivingReason
        // Offener Editor mit gewähltem Punkt und Prüfgrund (Befund der Gegenprüfung).
        input.editor = .choosingGoal(roomName: "Labor", isNewRoom: false, pointChosen: true)
        input.editorError = "Zu nah an Wand oder Möbel (mindestens 60 cm frei)"

        func drive(_ input: MapActionBarInput) throws -> MapActionBarDrive {
            guard case let .driving(value) = MapActionBarPolicy.content(input) else {
                throw BarTestError.unexpected("\(MapActionBarPolicy.content(input))")
            }
            return value
        }
        // Die Fahrt bleibt oben; der Editor steht als pausiert darunter.
        #expect(try drive(input) == MapActionBarDrive(
            roomName: "Küche", message: "Noch 2.10 m bis zum Raumziel.", progress: 0.4, isStale: false,
            canCancel: true, cancel: .none, requestProblem: nil, pausedEditor: "Fahrziel für „Labor“"
        ))
        #expect(MapActionBarPolicy.pausedEditorText("Fahrziel für „Labor“") ==
            "Fahrziel für „Labor“: pausiert, bis die Fahrt endet.")
        // Neuer Raum in jedem Schritt; ohne Editor keine Zeile.
        input.editor = .choosingGoal(roomName: "Bad", isNewRoom: true, pointChosen: false)
        #expect(try drive(input).pausedEditor == "Neuer Raum „Bad“")
        input.editor = .drawingRoom(pointCount: 2)
        #expect(try drive(input).pausedEditor == "Neuer Raum")
        input.editor = .namingRoom
        #expect(try drive(input).pausedEditor == "Neuer Raum")
        input.editor = .none
        #expect(try drive(input).pausedEditor == nil)
        // Veralteter Status: dieselbe Zeile, der Editor bleibt pausiert.
        input.editor = .choosingGoal(roomName: "Labor", isNewRoom: false, pointChosen: true)
        input.missionStatusIsFresh = false
        let stale = try drive(input)
        #expect(stale.isStale)
        #expect(stale.pausedEditor == "Fahrziel für „Labor“")

        // Fahrt beendet: erst das Ende (10 s), dann wieder der Editor mit Grund.
        input.missionStatusIsFresh = true
        input.missionStatus = try k6bMissionStatus(state: "success", activeCommand: toKitchen)
        input.roomEditBlockedReason = nil
        let arrived = RoomDriveOutcome(
            roomName: "Küche", roomID: "room-kueche", result: .arrived, message: "", finishedAt: now
        )
        input.driveOutcome = arrived
        #expect(MapActionBarPolicy.content(input) == .driveFinished(arrived))
        input.now = now.addingTimeInterval(10.01)
        #expect(MapActionBarPolicy.content(input) == .choosingGoal(MapActionBarGoalChoice(
            roomName: "Labor", isNewRoom: false, pointChosen: true,
            error: "Zu nah an Wand oder Möbel (mindestens 60 cm frei)", editBlockedReason: nil
        )))
    }

    @Test
    func mapActionBarKeepsADriveCutOffByAConnectionLossVisibleAsUnknown() throws {
        let now = Date(timeIntervalSinceReferenceDate: 46_000)
        let toLabor: [String: Any] = ["type": "go_to_room", "room": "Labor", "room_id": "room-labor"]
        let running = try k6bMissionStatus(state: "running", activeCommand: toLabor)
        // Nur eine laufende Raumfahrt wird zur unterbrochenen.
        #expect(InterruptedRoomDrive(lastStatus: nil) == nil)
        #expect(InterruptedRoomDrive(lastStatus: try k6bMissionStatus(state: "idle")) == nil)
        #expect(InterruptedRoomDrive(lastStatus: try k6bMissionStatus(state: "success", activeCommand: toLabor)) == nil)
        #expect(InterruptedRoomDrive(lastStatus: try k6bMissionStatus(
            state: "running", activeCommand: ["type": "explore"]
        )) == nil)
        #expect(InterruptedRoomDrive(lastStatus: try k6bMissionStatus(
            state: "running", activeCommand: toLabor, cancelPending: true
        )) != nil)
        let interrupted = try #require(InterruptedRoomDrive(lastStatus: running))
        let command = RobotCommand(type: "go_to_room", room: "Labor", roomID: "room-labor")
        #expect(interrupted.roomName == "Labor")
        #expect(interrupted.command == command)
        #expect(interrupted.lastState == "running" && interrupted.lastCommand == command)
        // Eine noch unbestätigte eigene „Hinfahren“-Anfrage ebenso: Der
        // Roboter kann sie angenommen haben. Gemerkt wird der letzte Status.
        let idle = try k6bMissionStatus(state: "idle")
        let requested = try #require(InterruptedRoomDrive(lastStatus: idle, unconfirmedDrive: command))
        #expect(requested.roomName == "Labor" && requested.command == command)
        #expect(requested.lastState == "idle" && requested.lastCommand == idle.activeCommand)
        #expect(InterruptedRoomDrive(lastStatus: idle, unconfirmedDrive: RoomDrivePolicy.cancelCommand) == nil)
        #expect(InterruptedRoomDrive(lastStatus: idle, unconfirmedDrive: nil) == nil)
        // Läuft schon eine Raumfahrt, gilt sie.
        let other = RobotCommand(type: "go_to_room", room: "Flur", roomID: "room-flur")
        #expect(InterruptedRoomDrive(lastStatus: running, unconfirmedDrive: other)?.roomName == "Labor")

        // Nach dem Verbindungsende: kein Status, keine Räume, Räume gesperrt.
        var input = MapActionBarInput(now: now)
        input.interruptedDrive = interrupted
        input.roomsKnown = false
        input.hasRooms = false
        input.roomEditBlockedReason = RoomDrivePolicy.roomEditLockedUnknownDriveReason
        let expected = MapActionBarInterruptedDrive(roomName: "Labor")
        #expect(MapActionBarPolicy.content(input) == .driveInterrupted(expected))
        #expect(expected.title == "Verbindung unterbrochen – ob Amadeus zu „Labor“ fährt, ist unbekannt.")
        #expect(MapActionBarInterruptedDrive.emergencyNote == "Im Notfall: Not-Halt am Roboter.")
        // Mit dem unbestätigten Abbruch und einem pausierten Editor.
        let unconfirmed = "Verbindung beendet, bevor der Roboter den Auftrag bestätigt hat. Nichts wird wiederholt."
        input.driveRequest = .problem(unconfirmed, at: now.addingTimeInterval(-1))
        input.editor = .choosingGoal(roomName: "Bad", isNewRoom: true, pointChosen: true)
        #expect(MapActionBarPolicy.content(input) == .driveInterrupted(MapActionBarInterruptedDrive(
            roomName: "Labor", requestProblem: unconfirmed, pausedEditor: "Neuer Raum „Bad“"
        )))
        // Vor Fahrtende, Speichern und Hinweis; ohne Frist und ohne Ausblenden.
        input.driveOutcome = RoomDriveOutcome(
            roomName: "Flur", roomID: nil, result: .arrived, message: "", finishedAt: now
        )
        input.writeFeedback = MapWriteFeedback(kind: .setGoal, roomName: "Bad", phase: .saving)
        input.now = now.addingTimeInterval(600)
        input.noticesDismissedAt = now.addingTimeInterval(500)
        #expect(MapActionBarPolicy.content(input) == .driveInterrupted(MapActionBarInterruptedDrive(
            roomName: "Labor", pausedEditor: "Neuer Raum „Bad“"
        )))
        // Sobald ein Status da ist, zählt nur er.
        input.missionStatus = running
        input.missionStatusIsFresh = true
        guard case .driving = MapActionBarPolicy.content(input) else {
            Issue.record("Erwartet: laufende Fahrt, war \(MapActionBarPolicy.content(input))")
            return
        }
        input.missionStatus = try k6bMissionStatus(state: "idle")
        #expect(MapActionBarPolicy.content(input) == .writing(
            MapWriteFeedback(kind: .setGoal, roomName: "Bad", phase: .saving)
        ))

        // Vergessen nur auf einer neu geöffneten Verbindung, die 5 s lang gar
        // keinen Missionsstatus liefert; ohne Verbindung nie.
        let opened = Date(timeIntervalSinceReferenceDate: 46_500)
        #expect(InterruptedRoomDrive.forgetInterval == 5)
        #expect(!InterruptedRoomDrive.shouldForget(
            missionStatusSeen: false, connectionOpenedAt: nil, now: opened.addingTimeInterval(600)
        ))
        #expect(!InterruptedRoomDrive.shouldForget(
            missionStatusSeen: false, connectionOpenedAt: opened, now: opened.addingTimeInterval(5)
        ))
        #expect(InterruptedRoomDrive.shouldForget(
            missionStatusSeen: false, connectionOpenedAt: opened, now: opened.addingTimeInterval(5.01)
        ))
        #expect(!InterruptedRoomDrive.shouldForget(
            missionStatusSeen: true, connectionOpenedAt: opened, now: opened.addingTimeInterval(60)
        ))
    }

    @Test
    func mapActionBarNeverClaimsNoRoomsWhileTheRoomLabelsAreUnknown() {
        let now = Date(timeIntervalSinceReferenceDate: 47_000)
        // Verbindungsende, Wiederverbinden, App-Start mit Offline-Stand: Die
        // Liste ist leer, weil nichts zusammenpasst – nicht, weil es keine
        // Räume gäbe.
        var input = MapActionBarInput(now: now)
        input.roomsKnown = false
        input.hasRooms = false
        #expect(MapActionBarPolicy.hintRoomsUnknown ==
            "Räume erscheinen, sobald Live-Karte und Raumbeschriftung da sind.")
        #expect(MapActionBarPolicy.content(input) == .hint(MapActionBarPolicy.hintRoomsUnknown))
        input.roomEditBlockedReason = "Die Karte ist nicht live. Raumänderungen bleiben gesperrt."
        #expect(MapActionBarPolicy.content(input) == .hint(
            "Räume erscheinen, sobald Live-Karte und Raumbeschriftung da sind. "
                + "Die Karte ist nicht live. Raumänderungen bleiben gesperrt."
        ))
        input.roomDriveMode = true
        #expect(MapActionBarPolicy.content(input) != .hint(MapActionBarPolicy.hintNoRoomsLocked))
        // Bekannt und leer: „Noch kein Raum“ stimmt.
        input.roomsKnown = true
        #expect(MapActionBarPolicy.content(input) == .hint(MapActionBarPolicy.hintNoRoomsLocked))
        input.roomEditBlockedReason = nil
        #expect(MapActionBarPolicy.content(input) == .hint(MapActionBarPolicy.hintNoRooms))
    }

    @Test
    func mapActionBarShowsWhyTheEditorWasDiscardedForTenSeconds() throws {
        let at = Date(timeIntervalSinceReferenceDate: 48_000)
        let text = "Die Kartenbasis hat sich geändert. Der Raumentwurf wurde verworfen."
        #expect(MapActionBarPolicy.editorNoticeSeconds == 10)
        func content(
            after seconds: TimeInterval,
            dismissed: TimeInterval? = nil,
            feedback: MapWriteFeedback? = nil,
            editor: MapEditorStep = .none
        ) -> MapActionBarContent {
            var input = MapActionBarInput(now: at.addingTimeInterval(seconds))
            input.editorNotice = MapActionBarNotice(text: text, at: at)
            input.noticesDismissedAt = dismissed.map { at.addingTimeInterval($0) }
            input.writeFeedback = feedback
            input.editor = editor
            return MapActionBarPolicy.content(input)
        }
        // Dort, wo eben noch der Editor stand: 10 s, oder bis zur nächsten Handlung.
        #expect(content(after: 0) == .notice(text))
        #expect(content(after: 10) == .notice(text))
        #expect(content(after: 10.01) == .hint(MapActionBarPolicy.hintRooms))
        #expect(content(after: 3, dismissed: -1) == .notice(text))
        #expect(content(after: 3, dismissed: 2) == .hint(MapActionBarPolicy.hintRooms))
        // Ein neuer Editor (eine Handlung) blendet sie aus.
        #expect(content(after: 3, dismissed: 2, editor: .drawingRoom(pointCount: 0)) ==
            .drawingRoom(MapActionBarDrawing(pointCount: 0, error: nil)))
        // Ein Ergebnis des Speicherns kommt davor.
        let saved = MapWriteFeedback(kind: .setGoal, roomName: "Labor", phase: .succeeded(at: at))
        #expect(content(after: 1, feedback: saved) == .writeResult(saved))
    }

    @Test
    func roomDriveOutcomeTrackerReportsAnEndInAConnectionGapButNotTheSameEndTwice() throws {
        let start = Date(timeIntervalSinceReferenceDate: 21_000)
        let toLabor: [String: Any] = ["type": "go_to_room", "room": "Labor", "room_id": "room-labor"]
        let command = RobotCommand(type: "go_to_room", room: "Labor", roomID: "room-labor")
        func status(_ state: String, message: String = "Bereit") throws -> MissionStatus {
            try k6bMissionStatus(state: state, message: message, activeCommand: toLabor)
        }

        // Grenze (dokumentiert): Endet eine zweite Fahrt in denselben Raum
        // genauso und kam ihr `running` nicht an, gibt es keine Meldung – der
        // Status trägt keine Kennung der Fahrt. Den häufigsten Fall (schon am
        // Ziel) sperrt `RoomDrivePolicy` vorher.
        var tracker = RoomDriveOutcomeTracker()
        #expect(tracker.observe(try status("running"), at: start) == nil)
        #expect(tracker.observe(try status("success"), at: start.addingTimeInterval(1))?.result == .arrived)
        #expect(tracker.observe(try status("success"), at: start.addingTimeInterval(30)) == nil)

        // Nach einer unterbrochenen Raumfahrt meldet der erste Status der
        // neuen Verbindung ein Ende in der Lücke.
        let wasRunning = try #require(InterruptedRoomDrive(lastStatus: try status("running")))
        var resumed = RoomDriveOutcomeTracker()
        resumed.resume(after: wasRunning)
        #expect(resumed.observe(try status("success", message: "Raumziel erreicht."), at: start.addingTimeInterval(40)) ==
            RoomDriveOutcome(
                roomName: "Labor", roomID: "room-labor", result: .arrived,
                message: "Raumziel erreicht.", finishedAt: start.addingTimeInterval(40)
            ))
        // Läuft sie noch, nichts; ihr späteres Ende wird gemeldet.
        var stillRunning = RoomDriveOutcomeTracker()
        stillRunning.resume(after: wasRunning)
        #expect(stillRunning.observe(try status("running"), at: start.addingTimeInterval(41)) == nil)
        #expect(stillRunning.observe(try status("canceled", message: "NOT-AUS: Raumfahrt beendet."),
                                     at: start.addingTimeInterval(42))?.result == .canceled)
        // Nach dem ersten Status wirkt resume nicht mehr.
        var late = RoomDriveOutcomeTracker()
        #expect(late.observe(try status("success"), at: start.addingTimeInterval(50)) == nil)
        late.resume(after: wasRunning)
        #expect(late.observe(try status("success"), at: start.addingTimeInterval(51)) == nil)

        // Unbestätigte Anfrage nach dem Ende einer gleichen Fahrt: Meldet der
        // Roboter danach dasselbe Ende, ist es das alte – keine Meldung; ein
        // anderes Ende wird gemeldet.
        let requested = try #require(InterruptedRoomDrive(lastStatus: try status("success"), unconfirmedDrive: command))
        var sameEnd = RoomDriveOutcomeTracker()
        sameEnd.resume(after: requested)
        #expect(sameEnd.observe(try status("success"), at: start.addingTimeInterval(60)) == nil)
        var otherEnd = RoomDriveOutcomeTracker()
        otherEnd.resume(after: requested)
        #expect(otherEnd.observe(try status("failed", message: "Nav2-Raumfahrt fehlgeschlagen."),
                                 at: start.addingTimeInterval(61))?.result == .failed)
        // Ohne Status vor der Lücke: wie eine neue Verbindung (kein Ende).
        let noStatus = try #require(InterruptedRoomDrive(lastStatus: nil, unconfirmedDrive: command))
        var blind = RoomDriveOutcomeTracker()
        blind.resume(after: noStatus)
        #expect(blind.observe(try status("success"), at: start.addingTimeInterval(70)) == nil)
    }

    // MARK: Hilfen Kartenleiste

    private enum BarTestError: Error {
        case unexpected(String)
    }

    private func barPose(x: Double, y: Double, yaw: Double) throws -> RobotPose {
        try RobotPose(
            positionX: x, positionY: y, positionZ: 0,
            orientationX: 0, orientationY: 0, orientationZ: sin(yaw / 2), orientationW: cos(yaw / 2),
            frameID: "map"
        )
    }

    /// Arbeitskopie: der erste Ordner oberhalb dieser Testdatei, der
    /// `src/robot_navigation/config/nav2_params_real.yaml` enthält.
    private func barRepositoryRoot(file: String = #filePath) -> URL? {
        var directory = URL(fileURLWithPath: file).deletingLastPathComponent()
        for _ in 0..<8 {
            let candidate = directory.appendingPathComponent("src/robot_navigation/config/nav2_params_real.yaml")
            if FileManager.default.fileExists(atPath: candidate.path) {
                return directory
            }
            directory.deleteLastPathComponent()
        }
        return nil
    }

    /// Schlüssel und Werte direkt unter `name:` (ohne Kommentare); `nil`, wenn
    /// es den Block nicht genau einmal gibt.
    private func barYAMLBlock(named name: String, in text: String) -> [String: String]? {
        let lines = text.components(separatedBy: "\n").map { line in
            String(line.split(separator: "#", maxSplits: 1, omittingEmptySubsequences: false).first ?? "")
        }
        let starts = lines.indices.filter {
            lines[$0].trimmingCharacters(in: .whitespaces) == "\(name):"
        }
        guard starts.count == 1, let start = starts.first else { return nil }
        let blockIndent = lines[start].prefix { $0 == " " }.count
        var childIndent: Int?
        var values: [String: String] = [:]
        for line in lines[(start + 1)...] {
            guard !line.trimmingCharacters(in: .whitespaces).isEmpty else { continue }
            let indent = line.prefix { $0 == " " }.count
            if indent <= blockIndent { break }
            if childIndent == nil { childIndent = indent }
            guard indent == childIndent else { continue }
            let parts = line.split(separator: ":", maxSplits: 1)
            guard parts.count == 2 else { continue }
            values[parts[0].trimmingCharacters(in: .whitespaces)] =
                parts[1].trimmingCharacters(in: .whitespaces)
        }
        return values
    }
}
