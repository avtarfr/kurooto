package io.github.avtarfr.kurooto

import android.annotation.SuppressLint
import android.content.Intent
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LoadingIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import org.json.JSONObject
import java.io.ByteArrayInputStream
import kotlin.concurrent.thread

/**
 * The chat's catch-up with the dashboard (0.10.3), as the app's floating sheets (ChatPickers.kt):
 *   - Compare: the same message to two or three AIs; their answers come into the chat (op msg.compare)
 *   - What was sent: the request behind one of Kurooto's answers, its AI, tools, prompt and context (msg.inspect,
 *     sealed for this phone like the being's requests: the call line can't read it)
 *   - A project's sheet: its instructions (edit and save), files and memory (add, forget), sealed the same way
 *   - An artifact: a code block full screen, to copy or share; HTML and SVG also as a preview that runs no script and
 *     reaches nothing (every request refused)
 * Each shows only while your computer offers it (its switches in the "sessions" message).
 */

/** Runs a sealed request (BeingAsk) off the main thread; the opened JSON (or {ok: false, note}) back on it. */
@Composable
private fun sealedAsk(cu: ChatUi, op: String, args: JSONObject, key: Any): JSONObject? {
    var got by remember(key) { mutableStateOf<JSONObject?>(null) }
    LaunchedEffect(key) {
        thread {
            val r = try { JSONObject(BeingAsk.send(cu.a, op, args.toString())) } catch (e: Exception) { JSONObject().put("ok", false).put("note", "That didn't come back.") }
            cu.a.h.post { got = r }
        }
    }
    return got
}

@Composable
private fun Waiting() = Row(Modifier.fillMaxWidth().padding(24.dp), horizontalArrangement = Arrangement.Center) { LoadingIndicator() }

@Composable
private fun Mono(text: String, max: Int = 360) {
    Surface(shape = RoundedCornerShape(16.dp), color = MaterialTheme.colorScheme.surfaceContainerHighest, modifier = Modifier.fillMaxWidth()) {
        SelectionContainer {
            Text(
                text, fontFamily = FontFamily.Monospace, style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.heightIn(max = max.dp).verticalScroll(rememberScrollState()).horizontalScroll(rememberScrollState()).padding(12.dp),
            )
        }
    }
}

// ------------------------------------------------------------------------------------------------ compare
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ColumnScope.CompareSheet(cu: ChatUi, m: ChatMsg, close: () -> Unit) {
    val brains = ChatStore.snap.brains
    val picked = remember(m.id) { mutableStateListOf<String>() }
    SheetHeader("Compare", "The message this answers, asked of two or three AIs; their answers come into the chat.")
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        brains.forEach { b ->
            FilterChip(b.id in picked, {
                if (b.id in picked) picked.remove(b.id) else if (picked.size < 3) picked.add(b.id)
            }, { Text(b.label) })
        }
    }
    SheetButton(if (picked.size < 2) "Pick two or three" else "Compare ${picked.size}", enabled = picked.size >= 2) {
        close()
        if (cu.demo) { cu.say("Demo: nothing was sent."); return@SheetButton }
        val list = picked.toList()
        thread { Chat.compare(cu.a, m.id, list) }
    }
}

// --------------------------------------------------------------------------------------------- what was sent
@Composable
fun ColumnScope.ContextSheet(cu: ChatUi, m: ChatMsg) {
    SheetHeader("What was sent", "The request behind this answer, as your AI got it.")
    if (cu.demo) { SheetText("Demo: there's no request behind this answer."); return }
    val r = sealedAsk(cu, "msg.inspect", JSONObject().put("target", m.id), m.id) ?: return Waiting()
    if (!r.optBoolean("ok")) { SheetText(r.optString("note", "Nothing to show.")); return }
    val head = listOf(r.optString("brain"), r.optString("model"), r.optString("effort")).filter { it.isNotEmpty() }.joinToString(" · ")
    SheetText(head + (if (r.has("seconds") && !r.isNull("seconds")) " · ${r.optDouble("seconds").toInt()} s" else "") +
        " · about ${r.optInt("tokens_about")} tokens")
    val tools = r.optJSONArray("tools")
    if (tools != null && tools.length() > 0) {
        Text("Tools it had (${tools.length()})", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Mono((0 until tools.length()).joinToString(", ") { i -> tools.optJSONObject(i)?.optString("name") ?: tools.optString(i) }, 120)
    }
    if (!r.optBoolean("kept", true)) SheetText("Its exact context is no longer kept (a restart, or more than 50 requests ago).")
    Text("What you asked, as sent", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    Mono(r.optString("prompt"))
    if (r.optString("context").isNotEmpty()) {
        Text("What it was told (context)", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Mono(r.optString("context"))
    }
}

// ---------------------------------------------------------------------------------------------- a project
@Composable
fun ColumnScope.ProjectSheet(cu: ChatUi, slug: String, title: String, close: () -> Unit) {
    var rev by remember { mutableStateOf(0) }
    SheetHeader(title, "Its instructions, files and memory. Files are added on the dashboard or with /project add.")
    if (cu.demo) { SheetText("Demo: projects live on your computer."); return }
    val r = sealedAsk(cu, "project.get", JSONObject().put("project", slug), "$slug:$rev") ?: return Waiting()
    val p = r.optJSONObject("project")
    if (!r.optBoolean("ok") || p == null) { SheetText(r.optString("note", "That project isn't there.")); return }
    var ins by remember(p.optString("instructions")) { mutableStateOf(p.optString("instructions")) }
    var line by remember { mutableStateOf("") }
    fun send(op: String, args: JSONObject, done: String) {
        thread {
            val got = try { JSONObject(BeingAsk.send(cu.a, op, args.put("project", slug).toString())) } catch (e: Exception) { JSONObject() }
            cu.a.h.post { cu.say(if (got.optBoolean("ok")) done else got.optString("note", "That didn't work.")); rev++ }
        }
    }
    Text("Instructions", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    OutlinedTextField(ins, { ins = it }, shape = MaterialTheme.shapes.large, modifier = Modifier.fillMaxWidth().heightIn(min = 120.dp, max = 260.dp))
    if (ins != p.optString("instructions")) SheetTonal("Save the instructions") { send("project.instructions", JSONObject().put("text", ins), "Saved; the previous ones are kept beside them.") }
    val files = p.optJSONArray("files")
    Text("Files (${files?.length() ?: 0})", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    for (i in 0 until (files?.length() ?: 0)) {
        val f = files!!.optJSONObject(i) ?: continue
        Text("${f.optString("name")} · ${ChatRules.size(f.optLong("size"))}" + f.optString("summary").let { if (it.isNotEmpty()) "\n$it" else "" },
            style = MaterialTheme.typography.bodyMedium)
    }
    val mem = p.optJSONArray("memory")
    Text("Memory (${mem?.length() ?: 0})", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    if (p.optBoolean("locked")) SheetText("Memory is locked on your computer for now.")
    for (i in 0 until (mem?.length() ?: 0)) {
        val row = mem!!.optJSONObject(i) ?: continue
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(row.optString("text"), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
            TextButton({ send("project.memory.forget", JSONObject().put("id", row.optLong("id")), "Forgot it.") }) { Text("Forget") }
        }
    }
    OutlinedTextField(line, { line = it.take(300) }, singleLine = true, label = { Text("A line to keep") }, shape = MaterialTheme.shapes.large, modifier = Modifier.fillMaxWidth())
    if (line.isNotBlank()) SheetTonal("Keep it") { val t = line; line = ""; send("project.memory.add", JSONObject().put("text", t), "Kept.") }
    SheetFlat("Done") { close() }
}

// -------------------------------------------------------------------------------------------- an artifact
@Composable
fun ColumnScope.ArtifactSheet(cu: ChatUi, lang: String, code: String) {
    val previewable = lang in setOf("html", "svg") || (lang.isEmpty() && code.trimStart().startsWith("<svg"))
    var preview by remember(code) { mutableStateOf(false) }
    SheetHeader(if (lang.isEmpty()) "Code" else lang.uppercase(), "${code.lines().size} lines")
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        TextButton({ cu.copy(code) }) { Text("Copy") }
        TextButton({ cu.share(code) }) { Text("Share") }
        if (previewable) TextButton({ preview = !preview }) { Text(if (preview) "The code" else "Preview") }
    }
    if (preview) SealedPreview(code, lang) else Mono(code, 480)
}

/** HTML or SVG drawn with no script and nothing fetched: every request the page makes is refused. */
@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun SealedPreview(code: String, lang: String) {
    AndroidView(
        factory = { c ->
            WebView(c).apply {
                settings.javaScriptEnabled = false
                settings.allowFileAccess = false
                settings.allowContentAccess = false
                settings.domStorageEnabled = false
                settings.blockNetworkLoads = true
                webViewClient = object : WebViewClient() {
                    override fun shouldInterceptRequest(view: WebView, req: WebResourceRequest) =
                        WebResourceResponse("text/plain", "utf-8", 403, "No", emptyMap(), ByteArrayInputStream(ByteArray(0)))
                    override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest): Boolean {
                        if (req.url.scheme == "https") context.startActivity(Intent(Intent.ACTION_VIEW, req.url).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                        return true
                    }
                }
                val page = if (lang == "svg" || !code.contains("<html", true) && code.trimStart().startsWith("<svg")) "<!doctype html><body style=\"margin:0\">$code</body>" else code
                loadDataWithBaseURL("about:blank", page, "text/html", "utf-8", null)
            }
        },
        onRelease = { it.destroy() },
        modifier = Modifier.fillMaxWidth().height(420.dp),
    )
}
