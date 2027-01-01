// Read a reduced PNG from stdin. Return the 8-bit instance map as a PGM.
import Foundation
import Vision
import CoreVideo
if #available(macOS 14.0, *) {
    let request = VNGenerateForegroundInstanceMaskRequest()
    let input = FileHandle.standardInput.readDataToEndOfFile()
    let handler = VNImageRequestHandler(data: input, options: [:])
    try handler.perform([request])
    guard let result = request.results?.first else { exit(1) }
    let buffer = result.instanceMask
    guard CVPixelBufferGetPixelFormatType(buffer) == kCVPixelFormatType_OneComponent8 else { exit(1) }
    CVPixelBufferLockBaseAddress(buffer, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
    let width = CVPixelBufferGetWidth(buffer)
    let height = CVPixelBufferGetHeight(buffer)
    let stride = CVPixelBufferGetBytesPerRow(buffer)
    let start = CVPixelBufferGetBaseAddress(buffer)!
    var data = Data("P5\n\(width) \(height)\n255\n".utf8)
    for y in 0..<height {
        data.append(Data(bytes: start.advanced(by: y * stride), count: width))
    }
    FileHandle.standardOutput.write(data)
} else { exit(1) }
