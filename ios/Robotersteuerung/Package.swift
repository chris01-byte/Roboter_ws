// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "RobotersteuerungProtocolChecks",
    platforms: [
        .macOS(.v13)
    ],
    targets: [
        .target(
            name: "Robotersteuerung",
            path: "Robotersteuerung",
            exclude: [
                "Assets.xcassets",
                "Info.plist",
                "PrivacyInfo.xcprivacy",
                "RobotersteuerungApp.swift",
                "Services/RobotController.swift",
                "Services/RobotMapController.swift",
                "Services/RobotMapController+TextOrder.swift",
                "Views"
            ],
            sources: [
                "Models/RobotModels.swift",
                "Models/RobotMapModels.swift",
                "Models/TextOrderModels.swift",
                "Models/TextOrderSettings.swift",
                "Models/TextOrderCardContent.swift",
                "Services/RosbridgeProtocol.swift",
                "Services/MapRosbridgeProtocol.swift",
                "Services/TextOrderProtocol.swift",
                "Services/TextOrderClient.swift",
                "Services/TextOrderSettingsStore.swift",
                "Services/TextOrderController.swift"
            ]
        ),
        .testTarget(
            name: "RobotersteuerungTests",
            dependencies: ["Robotersteuerung"],
            path: "RobotersteuerungTests",
            // Brauchen RobotMapController, den dieses Paket nicht mitbaut;
            // laufen im iOS-Test-Target (Xcode).
            exclude: [
                "RobotMapControllerFlowTests.swift",
                "TextOrderMapFlowTests.swift",
                "TextOrderSimulationTests.swift"
            ]
        )
    ]
)
