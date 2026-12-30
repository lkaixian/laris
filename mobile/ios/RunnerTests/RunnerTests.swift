import CryptoKit
import XCTest

@testable import Runner

final class RunnerTests: XCTestCase {
  /// The server reads the public key as X.509 and the signature as DER (src/api/app_auth.py); so does CryptoKit here.
  func testTheListKeySignsWhatTheServerCanCheck() throws {
    let der = try Keys.shared.publicKey("laris_test_key", false)
    XCTAssertEqual(der, try Keys.shared.publicKey("laris_test_key", false), "the same key the second time")
    let sig = try XCTUnwrap(Data(base64Encoded: try Keys.shared.sign("laris_test_key", "list\n1\n2", false, nil)))
    let key = try P256.Signing.PublicKey(derRepresentation: der)
    XCTAssertTrue(key.isValidSignature(try .init(derRepresentation: sig), for: Data("list\n1\n2".utf8)))
    XCTAssertFalse(key.isValidSignature(try .init(derRepresentation: sig), for: Data("other".utf8)))
  }

  func testOnlyWholeMatchesOfARuleCount() {
    XCTAssertTrue(Keys.shared.full("123456789", "[0-9]{9}"))
    for bad in ["1234567890", "123456789\n", "a|123456789"] { XCTAssertFalse(Keys.shared.full(bad, "[0-9]{9}")) }
  }
}
