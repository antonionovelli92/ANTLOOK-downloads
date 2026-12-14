package com.fsck.k9.preferences

import android.app.Instrumentation
import android.content.Context
import android.os.Bundle

/** Self-contained emulator test. No network permission. No access to ANTLOOK's app sandbox. */
class VaultCheck : Instrumentation() {
    private var mode = ""

    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        mode = arguments?.getString("mode") ?: ""
        start()
    }

    override fun onStart() {
        val result = Bundle()
        val pass = try {
            val vault = MailCredentialProtector()
            val prefs = targetContext.getSharedPreferences("test_only", Context.MODE_PRIVATE)
            val name = "test.oAuthState"
            val sample = """{"refresh_token":"synthetic-only"}"""
            when (mode) {
                "save" -> {
                    val value = vault.protect(name, sample)
                    check(value != vault.protect(name, sample) && "synthetic-only" !in value)
                    check(vault.read(name, value, mutableMapOf()) == sample)
                    check(vault.read("other.oAuthState", value, mutableMapOf()) == null)
                    check(prefs.edit().putString("sealed", value).commit())
                }
                "restore" -> {
                    val value = checkNotNull(prefs.getString("sealed", null))
                    check(vault.read(name, value, mutableMapOf()) == sample)
                    val server = "test.incomingServerSettings"
                    val data = vault.protect(server, """{"host":"example.org","password":"unique-sample"}""")
                    check("unique-sample" !in data)
                    val clear = checkNotNull(vault.read(server, data, mutableMapOf()))
                    check(org.json.JSONObject(clear).getString("password") == "unique-sample")
                    check(prefs.edit().clear().commit())
                }
                else -> error("Unknown operation")
            }
            result.putString("result", "ANDROID_KEYSTORE_PASS_" + mode)
            true
        } catch (e: Exception) {
            result.putString("result", e.javaClass.name)
            false
        }
        finish(if (pass) -1 else 0, result)
    }
}
