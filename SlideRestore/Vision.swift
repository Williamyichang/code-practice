import Foundation
import Vision

struct Line: Codable {
    var text: String
    var x, y, w, h: Double
    var confidence: Float
}
if #available(macOS 13.0, *) {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    req.recognitionLanguages = ["zh-Hant","en-US"]
    req.minimumTextHeight = 0.005
    let data = FileHandle.standardInput.readDataToEndOfFile()
    let handler = VNImageRequestHandler(data: data, options: [:])
    try handler.perform([req])
    let lines: [Line] = (req.results ?? []).compactMap { obs in
        guard let c = obs.topCandidates(1).first else { return nil }
        let b = obs.boundingBox
        return Line(text:c.string, x:Double(b.minX), y:1-Double(b.maxY), w:Double(b.width), h:Double(b.height), confidence:c.confidence*100)
    }
    FileHandle.standardOutput.write(try JSONEncoder().encode(lines))
} else {
    exit(2)
}
