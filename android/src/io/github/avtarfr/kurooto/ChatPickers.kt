package io.github.avtarfr.kurooto

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlin.concurrent.thread

/**
 * The chat's pickers (0.10.2), as the app's floating sheets: a new chat's project (when your computer has projects), a
 * chat's project, and a chat's AI with its effort and model. They change the chat here at once and tell your computer
 * (Chat.setProject, Chat.setBrain: ops session.project, session.brain); each shows only while your computer offers it
 * (its chat_projects and chat_pick_brain switches, in the "sessions" message).
 */
sealed class ChatPicker {
    object New : ChatPicker()
    class Project(val s: ChatSession) : ChatPicker()
    class Brain(val s: ChatSession) : ChatPicker()
    // (0.10.3) ChatSheets.kt
    class Compare(val m: ChatMsg) : ChatPicker()
    class Context(val m: ChatMsg) : ChatPicker()
    class ProjectInfo(val slug: String, val title: String) : ChatPicker()
    class Artifact(val lang: String, val code: String) : ChatPicker()
    // (0.13.0) ChatThreads.kt; slug "": every project's threads
    class Threads(val slug: String, val title: String) : ChatPicker()
    class BringIn(val s: ChatSession) : ChatPicker()
}

@Composable
fun ChatPickers(cu: ChatUi) {
    val p = cu.picker ?: return
    var leaving by remember(p) { mutableStateOf(false) }
    Sheet(leaving = leaving, onClose = { leaving = true }, onGone = { if (cu.picker === p) cu.picker = null }) {
        when (p) {
            is ChatPicker.New -> NewChatPick(cu) { leaving = true }
            is ChatPicker.Project -> ProjectPick(cu, p.s) { leaving = true }
            is ChatPicker.Brain -> BrainPick(cu, p.s) { leaving = true }
            is ChatPicker.Compare -> CompareSheet(cu, p.m) { leaving = true }
            is ChatPicker.Context -> ContextSheet(cu, p.m)
            is ChatPicker.ProjectInfo -> ProjectSheet(cu, p.slug, p.title) { leaving = true }
            is ChatPicker.Artifact -> ArtifactSheet(cu, p.lang, p.code)
            is ChatPicker.Threads -> ThreadsSheet(cu, p.slug, p.title) { leaving = true }
            is ChatPicker.BringIn -> BringInSheet(cu, p.s) { leaving = true }
        }
    }
}

/** One choice of a picker: a tonal card, the picked one in the secondary container with a tick. */
@Composable
private fun Choice(text: String, sub: String?, on: Boolean, icon: Int?, onClick: () -> Unit) {
    val cs = MaterialTheme.colorScheme
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(20.dp),
        color = if (on) cs.secondaryContainer else cs.surfaceContainerHighest,
        contentColor = if (on) cs.onSecondaryContainer else cs.onSurface,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(horizontal = 16.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            if (icon != null) {
                Icon(painterResource(icon), null, Modifier.size(22.dp))
                Spacer(Modifier.width(14.dp))
            }
            Column(Modifier.weight(1f)) {
                Text(text, style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                if (!sub.isNullOrEmpty()) Text(sub, style = MaterialTheme.typography.bodySmall, color = cs.onSurfaceVariant, maxLines = 2)
            }
            if (on) Icon(painterResource(R.drawable.ic_chat_check), contentDescription = "Picked", Modifier.padding(start = 8.dp))
        }
    }
}

@Composable
private fun Choices(content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) { content() }
}

/** New chat: on its own, or in one of your projects. */
@Composable
private fun ColumnScope.NewChatPick(cu: ChatUi, close: () -> Unit) {
    SheetHeader("New chat", "On its own, or in a project: its instructions, files and memory go with each message.")
    Choices {
        Choice("On its own", null, false, R.drawable.ic_chat_new) { close(); cu.newChatIn(null) }
        ChatStore.snap.projects.forEach { p -> Choice(p.title, null, false, R.drawable.ic_chat_folder) { close(); cu.newChatIn(p) } }
    }
}

/** The project a chat is in, or none. */
@Composable
private fun ColumnScope.ProjectPick(cu: ChatUi, s: ChatSession, close: () -> Unit) {
    SheetHeader("Project", "The chat keeps what was said; its next messages are made in the project you pick.")
    Choices {
        Choice("No project", null, s.project.isEmpty(), R.drawable.ic_chat_new) {
            close()
            if (s.project.isNotEmpty()) thread { Chat.setProject(cu.a, s.id, "", "") }
        }
        ChatStore.snap.projects.forEach { p ->
            Choice(p.title, null, s.project == p.slug, R.drawable.ic_chat_folder) {
                close()
                if (s.project != p.slug) thread { Chat.setProject(cu.a, s.id, p.slug, p.title) }
            }
        }
    }
}

private val EFFORTS = listOf("" to "Auto", "low" to "Low", "medium" to "Medium", "high" to "High")

/** The AI that answers in this chat, how hard it thinks and its model ("Your main AI", "Auto" and "Default" leave
 *  them to your computer's settings). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ColumnScope.BrainPick(cu: ChatUi, s: ChatSession, close: () -> Unit) {
    val brains = ChatStore.snap.brains
    var brain by remember(s.id) { mutableStateOf(s.brain) }
    var effort by remember(s.id) { mutableStateOf(s.effort) }
    var model by remember(s.id) { mutableStateOf(s.model) }
    SheetHeader("AI for this chat", "Only this chat. Your other chats keep theirs.")
    Choices {
        val main = brains.firstOrNull { it.main }
        Choice("Your main AI", main?.label, brain.isEmpty(), R.drawable.ic_chat_ai) { brain = ""; model = "" }
        brains.forEach { b ->
            Choice(b.label, if (b.main) "Your main AI" else null, brain == b.id, R.drawable.ic_chat_ai) {
                if (brain != b.id) model = ""
                brain = b.id
            }
        }
    }
    Text("How hard it thinks", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        EFFORTS.forEach { (k, label) -> FilterChip(effort == k, { effort = k }, { Text(label) }) }
    }
    if (brain.isNotEmpty()) {
        val models = brains.firstOrNull { it.id == brain }?.models.orEmpty()
        Text("Model", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(model.isEmpty(), { model = "" }, { Text("Default") })
            models.forEach { m -> FilterChip(model == m, { model = m }, { Text(m) }) }
        }
        OutlinedTextField(
            model, { model = it.filter { c -> c.isLetterOrDigit() || c in ".:/_-" }.take(80) },
            singleLine = true, label = { Text("Or type a model") }, shape = MaterialTheme.shapes.large,
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None),
            modifier = Modifier.fillMaxWidth(),
        )
    }
    SheetButton("Use these") {
        close()
        val m = if (brain.isEmpty()) "" else model.trim()
        if (brain != s.brain || effort != s.effort || m != s.model) thread { Chat.setBrain(cu.a, s.id, brain, effort, m) }
    }
}

/** For the top bar and the chat list: the AI a chat is set to, by its label ("" for the main one). */
fun brainLabel(s: ChatSession): String {
    if (s.brain.isEmpty()) return ""
    val b = ChatStore.snap.brains.firstOrNull { it.id == s.brain }
    return (b?.label ?: s.brain) + (if (s.model.isNotEmpty()) " · ${s.model}" else "")
}
