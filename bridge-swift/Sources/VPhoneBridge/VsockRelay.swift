import Foundation
import Virtualization
import Dispatch

protocol VsockRelayDelegate: AnyObject, Sendable {
    func relayDidReceiveData(_ data: Data)
    func relayDidConnect()
    func relayDidDisconnect(error: Error?)
}

actor VsockRelay: Sendable {
    private let socketDevice: VZVirtioSocketDevice
    private var connection: VZVirtioSocketConnection?
    private weak var delegate: VsockRelayDelegate?
    private let port: UInt32
    private var readSource: DispatchSourceRead?
    private let readQueue = DispatchQueue(label: "com.vphone.bridge.vsock.read")

    init(socketDevice: VZVirtioSocketDevice, delegate: (any VsockRelayDelegate)?, port: UInt32 = ProtocolConstants.vsockPort) {
        self.socketDevice = socketDevice
        self.delegate = delegate
        self.port = port
    }
    
    func setDelegate(_ delegate: VsockRelayDelegate) {
        self.delegate = delegate
    }

    func connect() async throws {
        let connection = try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<VZVirtioSocketConnection, Error>) in
            var continuationRef: CheckedContinuation<VZVirtioSocketConnection, Error>? = continuation

            socketDevice.connect(toPort: port) { result in
                switch result {
                case .success(let conn):
                    continuationRef?.resume(returning: conn)
                    continuationRef = nil
                case .failure(let error):
                    continuationRef?.resume(throwing: error)
                    continuationRef = nil
                }
            }
        }

        self.connection = connection
        setupReadSource(fileDescriptor: connection.fileDescriptor)
        await delegate?.relayDidConnect()
    }

    private func setupReadSource(fileDescriptor: Int32) {
        let source = DispatchSource.makeReadSource(fileDescriptor: fileDescriptor, queue: readQueue)
        
        source.setEventHandler { [weak self] in
            Task { [weak self] in
                await self?.handleReadEvent(fileDescriptor: fileDescriptor)
            }
        }
        
        source.setCancelHandler { [weak self] in
            Task { [weak self] in
                await self?.handleDisconnect(error: nil)
            }
        }
        
        source.resume()
        self.readSource = source
    }

    private func handleReadEvent(fileDescriptor: Int32) {
        var buffer = [UInt8](repeating: 0, count: 65536)
        let bytesRead = read(fileDescriptor, &buffer, buffer.count)
        
        if bytesRead > 0 {
            let data = Data(buffer[0..<bytesRead])
            delegate?.relayDidReceiveData(data)
        } else if bytesRead == 0 {
            handleDisconnect(error: nil)
        } else {
            let error = NSError(domain: NSPOSIXErrorDomain, code: Int(errno), userInfo: nil)
            handleDisconnect(error: error)
        }
    }

    func disconnect() {
        readSource?.cancel()
        readSource = nil
        connection?.close()
        connection = nil
    }

    func send(_ data: Data) async throws {
        guard let connection = connection else {
            throw BridgeError.connectionClosed
        }

        let fileDescriptor = connection.fileDescriptor
        var remaining = data
        
        while !remaining.isEmpty {
            let written = remaining.withUnsafeBytes { ptr in
                write(fileDescriptor, ptr.baseAddress, ptr.count)
            }
            
            if written < 0 {
                throw NSError(domain: NSPOSIXErrorDomain, code: Int(errno), userInfo: nil)
            }
            
            remaining = remaining.dropFirst(written)
        }
    }

    private func handleDisconnect(error: Error?) {
        readSource?.cancel()
        readSource = nil
        connection = nil
        delegate?.relayDidDisconnect(error: error)
    }
}
