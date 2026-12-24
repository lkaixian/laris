package my.laris.app

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.security.keystore.KeyGenParameterSpec
import android.provider.Settings
import android.security.keystore.KeyProperties
import android.security.keystore.UserNotAuthenticatedException
import android.util.Base64
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricManager.Authenticators.DEVICE_CREDENTIAL
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.MessageDigest
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

/**
 * The phone's two signing keys, made and kept in the Android Keystore. The private halves cannot be read out, by this app or any other.
 * LIST asks what is waiting and needs no prompt. APPROVAL signs answers, and its key only works for 20 seconds after the person has
 * confirmed with a fingerprint or the screen lock, so nothing in the background can approve a sign-in.
 */
class MainActivity : FlutterFragmentActivity() {
    private val list = "laris_list_key"
    private val approval = "laris_approval_key"
    private var channel: MethodChannel? = null
    private var code: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        if (savedInstanceState == null) take(intent)
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 31) window.setHideOverlayWindows(true)  // no other app may draw over an approval
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false)  // no business figures in the list of recent apps
        // the channel the server's push names: loud enough to show over other apps, because a sign-in only waits two minutes
        val channel = NotificationChannel("signins", "Sign-in requests", NotificationManager.IMPORTANCE_HIGH)
        getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (take(intent)) channel?.invokeMethod("link", null)
    }

    /** The website's Connect page came back: my.laris.app://connected?code=... */
    private fun take(i: Intent): Boolean {
        val u = i.data?.takeIf { it.scheme == "my.laris.app" && it.host == "connected" } ?: return false
        code = u.getQueryParameter("code")?.takeIf { it.matches(Regex("[A-Za-z0-9_-]{43}")) }
        return code != null
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        channel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "laris/keys")
        channel!!.setMethodCallHandler { call, result ->
            try {
                when (call.method) {
                    "publicKeys" -> result.success(mapOf("list" to publicKey(list, false), "approval" to publicKey(approval, true),
                        "thumb" to MessageDigest.getInstance("SHA-256").digest(store().getCertificate(list).publicKey.encoded).joinToString("") { "%02x".format(it) }))
                    "open" -> { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(call.argument<String>("url")!!)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); result.success(null) }
                    "takeLink" -> { result.success(code); code = null }
                    "sign" -> {
                        val message = call.argument<String>("message") ?: return@setMethodCallHandler result.error("args", "no message", null)
                        if (call.argument<Boolean>("approval") != true) {
                            result.success(sign(list, message, false))
                        } else {
                            if (call.argument<Boolean>("recent") == true) {
                                try { return@setMethodCallHandler result.success(sign(approval, message, true)) } catch (e: UserNotAuthenticatedException) { /* ask */ }
                            }
                            confirm(call.argument<String>("title") ?: "LARIS", call.argument<String>("subtitle") ?: "") { ok, failed ->
                                if (!ok) result.error(failed, null, null)
                                else try { result.success(sign(approval, message, true)) } catch (e: Exception) { result.error("key", e.javaClass.simpleName, null) }
                            }
                        }
                    }
                    "phone" -> result.success(mapOf("name" to (Settings.Global.getString(contentResolver, "device_name") ?: ""), "model" to model()))
                    "reset" -> { KeyStore.getInstance("AndroidKeyStore").apply { load(null); deleteEntry(list); deleteEntry(approval) }; result.success(null) }
                    else -> result.notImplemented()
                }
            } catch (e: Exception) {
                result.error("key", e.javaClass.simpleName, null)
            }
        }
    }

    /** "Samsung SM-S911B, Android 16", in plain ASCII because it travels in a header. */
    private fun model(): String {
        val maker = Build.MANUFACTURER.replaceFirstChar { it.uppercase() }
        val name = if (Build.MODEL.startsWith(maker, ignoreCase = true)) Build.MODEL else "$maker ${Build.MODEL}"
        return "$name, Android ${Build.VERSION.RELEASE}".filter { it in ' '..'~' && it !in "()" }.take(100)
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
