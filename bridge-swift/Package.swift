// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "VPhoneBridge",
    platforms: [
        .macOS(.v13)
    ],
    products: [
        .executable(name: "VPhoneBridge", targets: ["VPhoneBridge"])
    ],
    targets: [
        .executableTarget(
            name: "VPhoneBridge",
            path: "Sources/VPhoneBridge",
            linkerSettings: [
                .linkedFramework("Virtualization")
            ]
        )
    ]
)
