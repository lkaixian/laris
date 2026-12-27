package my.laris.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.security.keystore.KeyGenParameterSpec
import android.provider.MediaStore
import android.provider.Settings
import android.security.keystore.KeyProperties
import android.security.keystore.UserNotAuthenticatedException
import android.util.Base64
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricManager.Authenticators.DEVICE_CREDENTIAL
import androidx.biometric.BiometricPrompt
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.activity.result.contract.ActivityResultContracts.TakePicture
import androidx.core.content.FileProvider
import androidx.core.content.ContextCompat
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailability
import com.google.android.gms.common.moduleinstall.InstallStatusListener
import com.google.android.gms.common.moduleinstall.ModuleInstall
import com.google.android.gms.common.moduleinstall.ModuleInstallRequest
import com.google.android.gms.common.moduleinstall.ModuleInstallStatusUpdate.InstallState
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream
import java.io.File
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.MessageDigest
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

/**
 * The phone's two signing keys for each server, made and kept in the Android Keystore. The private halves cannot be read out, by this app or any other.
 * LIST asks what is waiting and needs no prompt. APPROVAL signs answers, and its key only works for 20 seconds after the person has
 * confirmed with a fingerprint or the screen lock, so nothing in the background can approve a sign-in.
 */
class MainActivity : FlutterFragmentActivity() {
    private val list = "laris_list_key"
    private val approval = "laris_approval_key"

    /** Every server gets keys of its own: with shared ones, a dishonest server could have the person sign something meant for another. Empty: the keys of before that. */
    private fun MethodCall.key(kind: String): String {
        val server = argument<String>("server") ?: ""
        return if (server.isEmpty()) kind else kind + "_" + MessageDigest.getInstance("SHA-256").digest(server.toByteArray()).joinToString("") { "%02x".format(it) }
    }
    private var channel: MethodChannel? = null
    private var code: String? = null
    private var scan: Map<String, String>? = null

    // Photos: the phone's own camera app and picker, so LARIS needs no permission for the camera or the gallery.
    // ponytail: a photo is lost if Android closes LARIS while the camera is open; keep it in saved state if that turns out to happen
    private var photo: MethodChannel.Result? = null
    private val shot by lazy { File(File(cacheDir, "photos").apply { mkdirs() }, "photo.jpg") }
    private val camera = registerForActivityResult(TakePicture()) { ok -> done(if (ok) Uri.fromFile(shot) else null) }
    private val gallery = registerForActivityResult(PickVisualMedia()) { done(it) }

    /** At most 2000 pixels a side, as JPEG: readable, and small enough for a slow connection. Decoding also turns it upright and drops the place it was taken. */
    private fun done(uri: Uri?) {
        val r = photo ?: return
        photo = null
        if (uri == null) return r.success(null)
        Thread {
            val bytes = try {
                val b = ImageDecoder.decodeBitmap(if (uri.scheme == "file") ImageDecoder.createSource(shot) else ImageDecoder.createSource(contentResolver, uri)) { d, info, _ ->
                    val k = maxOf(info.size.width, info.size.height) / 2000.0
                    if (k > 1) d.setTargetSize((info.size.width / k).toInt(), (info.size.height / k).toInt())
                    d.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                }
                ByteArrayOutputStream().also { b.compress(Bitmap.CompressFormat.JPEG, 85, it) }.toByteArray()
            } catch (e: Exception) { null } finally { shot.delete() }
            runOnUiThread { if (bytes == null) r.error("photo", "unreadable", null) else r.success(bytes) }
        }.start()
    }

    /**
     * Google Play services' own QR scanner over LARIS, so LARIS still needs no permission for the camera. Gives the text, or null when the person went back.
     * The first time on a phone Play services may have to fetch the scanner; it opens when that is done. Error "none": this phone has no Play services.
     */
    private fun scanCode(result: MethodChannel.Result) {
        if (GoogleApiAvailability.getInstance().isGooglePlayServicesAvailable(this) != ConnectionResult.SUCCESS) return result.error("none", null, null)
        val scanner = GmsBarcodeScanning.getClient(this, GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).enableAutoZoom().build())
        var answered = false
        fun once(f: () -> Unit) { if (!answered) { answered = true; f() } }
        fun open() = once {
            scanner.startScan().addOnSuccessListener { result.success(it.rawValue ?: "") }.addOnCanceledListener { result.success(null) }
                .addOnFailureListener { result.error("scanner", it.javaClass.simpleName, null) }
        }
        val modules = ModuleInstall.getClient(this)
        val progress = object : InstallStatusListener {
            override fun onInstallStatusUpdated(s: com.google.android.gms.common.moduleinstall.ModuleInstallStatusUpdate) {
                when (s.installState) {
                    InstallState.STATE_COMPLETED -> { modules.unregisterListener(this); open() }
                    InstallState.STATE_FAILED, InstallState.STATE_CANCELED -> { modules.unregisterListener(this); once { result.error("scanner", "install", null) } }
                }
            }
        }
        modules.installModules(ModuleInstallRequest.newBuilder().addApi(scanner).setListener(progress).build())
            .addOnSuccessListener { if (it.areModulesAlreadyInstalled()) open() }
            .addOnFailureListener { once { result.error("scanner", it.javaClass.simpleName, null) } }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        if (savedInstanceState == null) take(intent)
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 31) window.setHideOverlayWindows(true)  // no other app may draw over an approval
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)  // no business figures in the list of recent apps
        // the channel the server's push names: loud enough to show over other apps, because a sign-in only waits two minutes
        val channel = NotificationChannel("signins", "Sign-in requests", NotificationManager.IMPORTANCE_HIGH)
        val work = NotificationChannel("work", "Customers, quotes and payments", NotificationManager.IMPORTANCE_DEFAULT)
        getSystemService(NotificationManager::class.java).createNotificationChannels(listOf(channel, work))
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (take(intent)) channel?.invokeMethod("link", null)
    }

    /** The website's Connect page came back: my.laris.app://connected?code=... */
    private fun take(i: Intent): Boolean {
        val u = i.data?.takeIf { it.scheme == "my.laris.app" } ?: return false
        if (u.host == "scan") {  // a QR code, by way of the website's #/scan page: my.laris.app://scan?at=https://...&s=...
            val rules = mapOf("at" to "https?://[A-Za-z0-9.:-]{1,253}", "s" to "[A-Za-z0-9_-]{22}", "p" to "[0-9]{9}", "l" to "[A-Za-z0-9_-]{20,64}")
            scan = rules.mapNotNull { (k, rule) -> u.getQueryParameter(k)?.takeIf { it.matches(Regex(rule)) }?.let { k to it } }.toMap()
            return true
        }
        if (u.host != "connected") return false
        code = u.getQueryParameter("code")?.takeIf { it.matches(Regex("[A-Za-z0-9_-]{43}")) }
        return code != null
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        channel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "laris/keys")
        channel!!.setMethodCallHandler { call, result ->
            try {
                when (call.method) {
                    "publicKeys" -> result.success(mapOf("list" to publicKey(call.key(list), false), "approval" to publicKey(call.key(approval), true),
                        "thumb" to MessageDigest.getInstance("SHA-256").digest(store().getCertificate(call.key(list)).publicKey.encoded).joinToString("") { "%02x".format(it) }))
                    "open" -> { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(call.argument<String>("url")!!)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); result.success(null) }
                    "photo" -> {
                        photo?.success(null)
                        photo = result
                        if (call.argument<Boolean>("camera") == true) camera.launch(FileProvider.getUriForFile(this, "my.laris.app.photos", shot))
                        else gallery.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly))
                    }
                    "takeScan" -> { result.success(scan); scan = null }
                    "scan" -> scanCode(result)
                    "camera" -> { startActivity(Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); result.success(null) }
                    "takeLink" -> { result.success(code); code = null }
                    "sign" -> {
                        val message = call.argument<String>("message") ?: return@setMethodCallHandler result.error("args", "no message", null)
                        if (call.argument<Boolean>("approval") != true) {
                            result.success(sign(call.key(list), message, false))
                        } else {
                            if (call.argument<Boolean>("recent") == true) {
                                try { return@setMethodCallHandler result.success(sign(call.key(approval), message, true)) } catch (e: UserNotAuthenticatedException) { /* ask */ }
                            }
                            confirm(call.argument<String>("title") ?: "LARIS", call.argument<String>("subtitle") ?: "") { ok, failed ->
                                if (!ok) result.error(failed, null, null)
                                else try { result.success(sign(call.key(approval), message, true)) } catch (e: Exception) { result.error("key", e.javaClass.simpleName, null) }
                            }
                        }
                    }
                    "phone" -> result.success(mapOf("name" to (Settings.Global.getString(contentResolver, "device_name") ?: ""), "model" to model(), "id" to phoneId()))
                    "safety" -> result.success(safety())
                    "reset" -> { KeyStore.getInstance("AndroidKeyStore").apply { load(null); deleteEntry(call.key(list)); deleteEntry(call.key(approval)) }; result.success(null) }
                    else -> result.notImplemented()
                }
            } catch (e: Exception) {
                result.error("key", e.javaClass.simpleName, null)
            }
        }
    }

    /**
     * "rooted", "developer" or "". ponytail: looks for the su program and a system signed with public test keys, which finds an ordinary root. A root that hides itself
     * is not found; that needs Google's Play Integrity, checked on the server.
     */
    private fun safety(): String {
        val places = (System.getenv("PATH") ?: "").split(":") + listOf("/sbin", "/system/bin", "/system/xbin", "/system/sbin", "/vendor/bin", "/su/bin", "/data/local/bin", "/data/local/xbin", "/data/local")
        if (Build.TAGS?.contains("test-keys") == true || places.any { it.isNotEmpty() && File(it, "su").exists() }) return "rooted"
        return if (Settings.Global.getInt(contentResolver, Settings.Global.DEVELOPMENT_SETTINGS_ENABLED, 0) != 0) "developer" else ""
    }

    /** "Samsung SM-S911B, Android 16", in plain ASCII because it travels in a header. */
    private fun model(): String {
        val maker = Build.MANUFACTURER.replaceFirstChar { it.uppercase() }
        val name = if (Build.MODEL.startsWith(maker, ignoreCase = true)) Build.MODEL else "$maker ${Build.MODEL}"
        return "$name, Android ${Build.VERSION.RELEASE}".filter { it in ' '..'~' && it !in "()" }.take(100)
    }

    /** Android's ID for this app on this phone: other apps see another one, and it outlives uninstalling. Hashed, so the ID itself never leaves. */
    @android.annotation.SuppressLint("HardwareIds")
    private fun phoneId(): String {
        val id = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: return ""
        return MessageDigest.getInstance("SHA-256").digest("my.laris.app\n$id".toByteArray()).joinToString("") { "%02x".format(it) }
    }

    private fun store(): KeyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    private fun ensure(alias: String, needsPerson: Boolean) {
        if (store().containsAlias(alias)) return
        val spec = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_SIGN)
            .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
            .setDigests(KeyProperties.DIGEST_SHA256)
        if (needsPerson) {
            spec.setUserAuthenticationRequired(true)
                .setUserAuthenticationParameters(20, KeyProperties.AUTH_BIOMETRIC_STRONG or KeyProperties.AUTH_DEVICE_CREDENTIAL)
                .setInvalidatedByBiometricEnrollment(false)
        }
        KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore").apply { initialize(spec.build()) }.generateKeyPair()
    }

    private fun publicKey(alias: String, needsPerson: Boolean): String {
        ensure(alias, needsPerson)
        return Base64.encodeToString(store().getCertificate(alias).publicKey.encoded, Base64.NO_WRAP)
    }

    private fun sign(alias: String, message: String, needsPerson: Boolean): String {
        ensure(alias, needsPerson)
        val signer = Signature.getInstance("SHA256withECDSA")
        signer.initSign(store().getKey(alias, null) as PrivateKey)
        signer.update(message.toByteArray(Charsets.UTF_8))
        return Base64.encodeToString(signer.sign(), Base64.NO_WRAP)
    }

    private fun confirm(title: String, subtitle: String, done: (Boolean, String) -> Unit) {
        val prompt = BiometricPrompt(this, ContextCompat.getMainExecutor(this), object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(r: BiometricPrompt.AuthenticationResult) = done(true, "")
            override fun onAuthenticationError(code: Int, message: CharSequence) =
                done(false, if (code == BiometricPrompt.ERROR_USER_CANCELED || code == BiometricPrompt.ERROR_CANCELED || code == BiometricPrompt.ERROR_NEGATIVE_BUTTON) "cancelled" else "unavailable")
        })
        prompt.authenticate(
            BiometricPrompt.PromptInfo.Builder().setTitle(title).setSubtitle(subtitle)
                .setAllowedAuthenticators(BIOMETRIC_STRONG or DEVICE_CREDENTIAL).build()
        )
    }
}
