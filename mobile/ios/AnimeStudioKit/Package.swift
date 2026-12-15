// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "AnimeStudioKit",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "AnimeStudioKit", targets: ["AnimeStudioKit"])],
    targets: [
        .target(name: "VSLame",path: "Sources/VSNative/Lame",
                exclude: ["COPYING","README","ChangeLog","config.h.in","source.json","libmp3lame/Makefile.am"],
                publicHeadersPath: "include",cSettings: [.headerSearchPath("."),.define("HAVE_CONFIG_H")],linkerSettings: [.linkedLibrary("m")]),
        .target(name: "VSNative",dependencies: ["VSLame"],exclude: ["Lame"],publicHeadersPath: "include",linkerSettings: [.linkedLibrary("z")]),
        .target(name: "AnimeStudioKit", dependencies: ["VSNative"]),
        .testTarget(name: "AnimeStudioKitTests", dependencies: ["AnimeStudioKit"])
    ],
    swiftLanguageModes: [.v6]
)
