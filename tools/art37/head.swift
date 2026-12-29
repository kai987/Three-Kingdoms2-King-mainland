// Measure the first scanline of a portrait silhouette. Never edit the source image.
import Foundation
import Vision
import CoreGraphics
import ImageIO

let engine = VNGeneratePersonSegmentationRequest()
engine.qualityLevel = .balanced
engine.outputPixelFormat = kCVPixelFormatType_OneComponent8
for item in CommandLine.arguments.dropFirst() {
    autoreleasepool {
        let url = URL(fileURLWithPath: item)
        let handler = VNImageRequestHandler(url: url, options: [:])
        do {
            try handler.perform([engine])
            guard let plane = engine.results?.first?.pixelBuffer else { print("\(item) -1"); return }
            CVPixelBufferLockBaseAddress(plane, .readOnly)
            defer { CVPixelBufferUnlockBaseAddress(plane, .readOnly) }
            let w = CVPixelBufferGetWidth(plane), h = CVPixelBufferGetHeight(plane)
            let p = CVPixelBufferGetBaseAddress(plane)!.assumingMemoryBound(to: UInt8.self)
            let stride = CVPixelBufferGetBytesPerRow(plane)
            var y = 0
            while y < h {
                var dark = 0
                for x in w/9..<(w-w/9) where p[y*stride+x] > 95 {dark += 1}
                if dark > max(2,w/100) {break}
                y += 1
            }
            print("\(item) \(Double(y)/Double(h))")
        } catch { print("\(item) -1") }
    }
}
