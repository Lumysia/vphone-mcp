import Foundation
import Virtualization

enum VPhoneBridgeCLI {
    static func main() async {
        let arguments = CommandLine.arguments
        var socketPath = ProtocolConstants.defaultSocketPath
        
        if arguments.contains("--help") || arguments.contains("-h") {
            printUsage()
            return
        }
        
        if let socketIndex = arguments.firstIndex(of: "--socket-path") {
            guard socketIndex + 1 < arguments.count else {
                print("Error: --socket-path requires a value")
                exit(1)
            }
            socketPath = arguments[socketIndex + 1]
        }
        
        print("VPhoneBridge requires a VZVirtioSocketDevice from a running VM.")
        print("In production, this bridge is embedded in vphone-cli which provides the socket device.")
        print("Socket path configured: \(socketPath)")
        
        let terminationStream = setupSignalHandling()
        await terminationStream.first { _ in true }
    }
    
    static func printUsage() {
        print("VPhoneBridge - Bridge between UDS clients and VPhone VM vsock")
        print("")
        print("Usage: VPhoneBridge [options]")
        print("")
        print("Options:")
        print("  --socket-path <path>  Path for Unix Domain Socket (default: ~/.vphone/bridge.sock)")
        print("  --help, -h            Show this help message")
        print("")
        print("Note: This bridge requires a VZVirtioSocketDevice from a running VM.")
        print("      It is typically embedded in vphone-cli rather than run standalone.")
    }
    
    static func setupSignalHandling() -> AsyncStream<Void> {
        AsyncStream { continuation in
            let signalSource = DispatchSource.makeSignalSource(signal: SIGINT, queue: .main)
            signal(SIGINT, SIG_IGN)
            
            let termSource = DispatchSource.makeSignalSource(signal: SIGTERM, queue: .main)
            signal(SIGTERM, SIG_IGN)
            
            var finished = false
            
            signalSource.setEventHandler {
                guard !finished else { return }
                finished = true
                continuation.finish()
            }
            
            termSource.setEventHandler {
                guard !finished else { return }
                finished = true
                continuation.finish()
            }
            
            signalSource.resume()
            termSource.resume()
            
            continuation.onTermination = { _ in
                signalSource.cancel()
                termSource.cancel()
            }
        }
    }
    
    static func runBridge(socketDevice: VZVirtioSocketDevice, socketPath: String = ProtocolConstants.defaultSocketPath) async throws {
        let bridge = try await BridgeCore(socketDevice: socketDevice, socketPath: socketPath)
        
        let terminationStream = setupSignalHandling()
        
        try await bridge.start()
        
        await terminationStream.first { _ in true }
        
        await bridge.stop()
    }
}
