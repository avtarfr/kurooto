package io.github.avtarfr.kurooto

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.LoadingIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import org.json.JSONArray
import org.json.JSONObject
import kotlin.concurrent.thread

/**
 * Projects with threads (0.13.0), while your computer has them on ("threads" in its switches). A chat of the list says
 * what it is (role: a project's "main" chat, a "thread", the "agent" chat for everything) and how a thread stands
 * (state: waiting, working, ready, idle, done); the drawer groups them by project. The sheet here is the dashboard's
 * overview: the threads by state with Stop / Done / Open again, a box to start one, the schedule and the project's
 * switches; for a project of the old kind, what converting does and Convert. Everything goes through one sealed op,
 * project.threads {act, project, ...}, so the call line can't read it.
 */
val THREAD_STATES = mapOf(
    "waiting" to "Waiting on you", "working" to "Working", "ready" to "Ready to look at", "idle" to "Idle", "done" to "Done",
)

/** How a thread stands, as a dot: filled when there's something for you, a ring when idle; it breathes at work. */
@Composable
fun ThreadDot(state: String, size: Dp = 12.dp, modifier: Modifier = Modifier) {
    val cs = MaterialTheme.colorScheme
    val word = THREAD_STATES[state] ?: return
    val m = modifier.size(size).semantics { contentDescription = word }
    when (state) {
        "waiting" -> Box(m.background(cs.tertiary, CircleShape))
        "ready" -> Box(m.background(cs.primary, CircleShape))
        "working" -> {
            val breathe = if (LocalReducedMotion.current) 1f else {
                val v by rememberInfiniteTransition(label = "thread").animateFloat(
                    1f, 0.35f, infiniteRepeatable(tween(700), RepeatMode.Reverse), label = "breathe",
                )
                v
            }
            Box(m.alpha(breathe).background(cs.primary, CircleShape))
        }
        "done" -> Box(m.background(cs.outlineVariant, CircleShape))
        else -> Box(m.border(1.5.dp, cs.outline, CircleShape))
    }
}

private fun JSONArray?.objects(): List<JSONObject> = (0 until (this?.length() ?: 0)).mapNotNull { this!!.optJSONObject(it) }

@Composable
private fun Label(text: String) = Text(text, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)

/** slug: the project's, "" for the Agent chat's threads (and every project's). */
@Composable
fun ColumnScope.ThreadsSheet(cu: ChatUi, slug: String, title: String, close: () -> Unit) {
    var got by remember(slug) { mutableStateOf<JSONObject?>(null) }
    var busy by remember(slug) { mutableStateOf(false) }
    val all = slug.isEmpty()
    SheetHeader(if (all) "Threads everywhere" else title, "Threads are separate chats that each work on one thing.")
    if (cu.demo) { SheetText("Demo: threads work on your computer."); return }

    fun ask(args: JSONObject, done: (JSONObject) -> Unit = {}) {
        busy = true
        if (!args.has("project")) args.put("project", slug)
        if (all) args.put("all", true)
        thread {
            val r = try { JSONObject(BeingAsk.send(cu.a, "project.threads", args.toString())) } catch (e: Exception) {
                JSONObject().put("ok", false).put("note", "That didn't come back.")
            }
            cu.a.h.post {
                busy = false
                if (r.has("page") || r.has("preview") || got == null) got = r
                if (args.optString("act") !in setOf("page", "preview")) cu.say(r.optString("note"))
                done(r)
            }
        }
    }
    LaunchedEffect(slug) { ask(JSONObject().put("act", "page")) }
    val r = got ?: return Row(Modifier.fillMaxWidth().padding(24.dp), horizontalArrangement = Arrangement.Center) { LoadingIndicator() }
    val p = r.optJSONObject("page")

    if (p == null || !p.optBoolean("on")) { // the old kind: what converting does, then Convert
        LaunchedEffect(r) { if (r.optBoolean("ok") && !r.has("preview")) ask(JSONObject().put("act", "preview")) }
        SheetText(r.optString("note").ifEmpty { "Threads aren't on for this project." })
        if (r.has("preview")) SheetButton("Convert this project", !busy) { ask(JSONObject().put("act", "convert")) }
        SheetFlat("Close") { close() }
        return
    }

    val groups = p.optJSONArray("groups").objects().filter { (it.optJSONArray("threads")?.length() ?: 0) > 0 }
    if (groups.isEmpty()) SheetText("No threads yet.")
    groups.forEach { g ->
        var open by remember(slug, g.optString("id")) { mutableStateOf(g.optString("id") != "done") }
        val rows = g.optJSONArray("threads").objects()
        Row(Modifier.fillMaxWidth().clickable { open = !open }.padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Label("${g.optString("title")} (${rows.size})")
        }
        if (open) rows.take(30).forEach { t ->
            ThreadRow(t, !busy, { cu.open(t.optString("id")); cu.closeDrawer(); close() }) { act ->
                ask(JSONObject().put("act", act).put("thread", t.optString("id")).put("project", t.optString("slug")))
            }
        }
    }

    Label("Start one")
    var task by remember(slug) { mutableStateOf("") }
    var files by remember(slug) { mutableStateOf(false) }
    OutlinedTextField(
        task, { task = it.take(4000) }, placeholder = { Text("What should it do?") }, shape = MaterialTheme.shapes.large,
        modifier = Modifier.fillMaxWidth().heightIn(min = 88.dp, max = 200.dp),
    )
    if (!all) SwitchRow("May change the project's files", "It works on a copy; nothing changes until you say yes.", files, true) { files = it }
    if (task.isNotBlank()) SheetButton("Start", !busy) {
        ask(JSONObject().put("act", "start").put("text", task.trim()).put("files", files)) { if (it.optBoolean("ok")) { task = ""; files = false } }
    }

    val settings = p.optJSONArray("settings").objects()
    val every = p.optJSONArray("every").objects()
    if (settings.firstOrNull { it.optString("key") == "scheduled" }?.optBoolean("on") == true || every.isNotEmpty()) {
        Label("On a schedule")
        every.forEach { e ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(e.optString("label"), style = MaterialTheme.typography.titleMedium)
                    Text(e.optString("what"), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 3, overflow = TextOverflow.Ellipsis)
                }
                TextButton({ ask(JSONObject().put("act", "unschedule").put("id", e.optString("id"))) }, enabled = !busy) { Text("Take off") }
            }
        }
        var plan by remember(slug) { mutableStateOf("") }
        OutlinedTextField(plan, { plan = it.take(600) }, singleLine = true, label = { Text("weekdays at 9: look for new papers") }, shape = MaterialTheme.shapes.large, modifier = Modifier.fillMaxWidth())
        if (plan.isNotBlank()) SheetTonal("Add it", !busy) { ask(JSONObject().put("act", "every").put("text", plan.trim())) { if (it.optBoolean("ok")) plan = "" } }
    }

    Label("Switches")
    val agent = settings.any { it.optString("key") == "agent" && it.optBoolean("on") }
    settings.filter { agent || it.optString("key") !in setOf("briefing", "pick_up", "remind") }.forEach { s ->
        SwitchRow(s.optString("title"), if (s.optBoolean("can", true)) null else "Off for every project in Settings", s.optBoolean("on"), s.optBoolean("can", true) && !busy) {
            ask(JSONObject().put("act", "set").put("key", s.optString("key")).put("on", it))
        }
    }
    p.optJSONObject("limits")?.let { l ->
        Text(
            "Today: ${l.optInt("threads")} of ${l.optInt("a_day")} threads started, ${l.optInt("ai")} of ${l.optInt("ai_a_day")} AI requests. Up to ${l.optInt("at_once")} work at once.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
    if (!all) SheetFlat("Back to plain chats", !busy) { ask(JSONObject().put("act", "back")) { close() } }
    SheetFlat("Close") { close() }
}

@Composable
private fun ThreadRow(t: JSONObject, enabled: Boolean, open: () -> Unit, act: (String) -> Unit) {
    val cs = MaterialTheme.colorScheme
    val (what, word) = when (t.optString("state")) {
        "working" -> "stop" to "Stop"
        "done" -> "open" to "Open again"
        else -> "done" to "Done"
    }
    Surface(onClick = open, shape = RoundedCornerShape(20.dp), color = cs.surfaceContainerHighest, modifier = Modifier.fillMaxWidth()) {
        Row(Modifier.padding(start = 16.dp, end = 8.dp, top = 10.dp, bottom = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            ThreadDot(t.optString("state"))
            Spacer(Modifier.width(14.dp))
            Column(Modifier.weight(1f)) {
                Text(t.optString("title"), style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                val sub = listOf(t.optString("project"), t.optString("line")).filter { it.isNotEmpty() }.joinToString(" · ")
                if (sub.isNotEmpty()) Text(sub, style = MaterialTheme.typography.bodyMedium, color = cs.onSurfaceVariant, maxLines = 3, overflow = TextOverflow.Ellipsis)
            }
            Spacer(Modifier.width(8.dp))
            FilledTonalButton({ act(what) }, enabled = enabled) { Text(word) }
        }
    }
}

@Composable
private fun SwitchRow(text: String, sub: String?, on: Boolean, enabled: Boolean, change: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(enabled = enabled) { change(!on) }.padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(text, style = MaterialTheme.typography.bodyLarge)
            if (sub != null) Text(sub, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Spacer(Modifier.width(12.dp))
        Switch(on, { change(it) }, enabled = enabled)
    }
}

/** Which project gets a copy of this chat as a thread; the chat itself stays as it is. */
@Composable
fun ColumnScope.BringInSheet(cu: ChatUi, s: ChatSession, close: () -> Unit) {
    var busy by remember { mutableStateOf(false) }
    SheetHeader("Copy into a project", "The copy works as a thread there, with that project's instructions and files. This chat stays as it is.")
    threadProjects(ChatStore.snap).filter { it.slug != s.project }.forEach { p ->
        Surface(
            onClick = {
                if (!busy) {
                    busy = true
                    thread {
                        val r = try {
                            JSONObject(BeingAsk.send(cu.a, "project.threads", JSONObject().put("act", "bring_in").put("project", p.slug).put("session", s.id).toString()))
                        } catch (e: Exception) { JSONObject().put("note", "That didn't come back.") }
                        cu.a.h.post { cu.say(r.optString("note")); if (r.optString("session").isNotEmpty()) cu.open(r.optString("session")); close() }
                    }
                }
            },
            shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.surfaceContainerHighest, modifier = Modifier.fillMaxWidth(),
        ) {
            Row(Modifier.padding(horizontal = 16.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(painterResource(R.drawable.ic_chat_folder), null, Modifier.size(22.dp))
                Spacer(Modifier.width(14.dp))
                Text(p.title, style = MaterialTheme.typography.titleMedium)
            }
        }
    }
    SheetFlat("Cancel") { close() }
}

/** The projects with a main chat, told by the chats themselves. */
fun threadProjects(snap: ChatSnapshot): List<ChatProject> =
    snap.sessions.filter { it.role == "main" && it.project.isNotEmpty() }.map { ChatProject(it.project, it.projectTitle.ifEmpty { it.project }) }.sortedBy { it.title.lowercase() }
