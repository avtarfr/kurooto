package io.github.avtarfr.kurooto

import android.annotation.SuppressLint
import android.content.Context
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.view.MotionEvent
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.util.regex.Pattern

/**
 * A chat message with maths (0.10.3, Settings → Chat → Maths with KaTeX): drawn by the dashboard Chat page's own
 * formatter and KaTeX (assets/math/msg.html, static/chatmd.js made at build time from chat.js) in a small WebView sized
 * to its content, so maths looks as it does on your computer: fractions, matrices, aligned equations. Messages without
 * maths stay native Compose text.
 *
 * The WebView serves only the app's own files (no network), runs no page but its own, and takes no touches: holding the
 * message still opens its menu (Copy, Share, Ask again), and a formula too wide for the bubble is drawn smaller to fit.
 * Links inside such a message aren't tappable (Copy has them). A WebView too old for the formatter (Chrome < 80) gets
 * the native text instead ([MathView.usable]).
 */
object MathView {
    private const val HOST = "appassets.androidplatform.net"
    const val PAGE = "https://$HOST/math/msg.html"
    private val ASSET = Pattern.compile("/(math/msg\\.html|static/chatmd\\.js|static/vendor/katex/[\\w.-]+(/[\\w.-]+)?)")
    private const val MIN_CHROME = 80 // chatmd.js uses ?? and lookbehind
    @Volatile private var chrome = -1

    /** This phone's WebView can draw it. */
    fun usable(c: Context): Boolean {
        if (chrome < 0) {
            chrome = try {
                val m = Pattern.compile("Chrome/(\\d+)").matcher(WebSettings.getDefaultUserAgent(c))
                if (m.find()) m.group(1)!!.toInt() else 0
            } catch (e: Exception) {
                0
            }
        }
        return chrome >= MIN_CHROME
    }

    fun css(c: Color): String = "#%08x".format(c.toArgb()).let { "#" + it.substring(3) + it.substring(1, 3) } // #rrggbbaa

    /** Only the page, the formatter and KaTeX, from the app's assets; anything else is refused. */
    fun serve(c: Context, u: Uri?): WebResourceResponse {
        val head = mapOf("Cache-Control" to "no-store")
        val path = u?.path
        if (u != null && u.scheme == "https" && u.host == HOST && path != null && ASSET.matcher(path).matches() && ".." !in path) {
            try {
                val type = when {
                    path.endsWith(".html") -> "text/html"
                    path.endsWith(".js") -> "text/javascript"
                    path.endsWith(".css") -> "text/css"
                    path.endsWith(".woff2") -> "font/woff2"
                    else -> "application/octet-stream"
                }
                return WebResourceResponse(type, if (path.endsWith(".woff2")) null else "utf-8", 200, "OK", head, c.assets.open(path.substring(1)))
            } catch (_: Exception) { /* not in this app */ }
        }
        return WebResourceResponse("text/plain", "utf-8", 404, "Not here", head, ByteArrayInputStream(ByteArray(0)))
    }
}

/** A WebView that never takes a touch: the bubble around it handles them (hold for the menu, swipe to reply). */
@SuppressLint("ViewConstructor")
private class StillWeb(c: Context) : WebView(c) {
    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent?) = false
    override fun dispatchTouchEvent(event: MotionEvent?) = false
}

/** The message's text drawn with KaTeX; its height follows the page's. */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun MathText(text: String, fg: Color, link: Color, code: Color, line: Color, modifier: Modifier = Modifier) {
    var px by remember { mutableIntStateOf(0) }
    val colours = remember(fg, link, code, line) {
        JSONObject().put("fg", MathView.css(fg)).put("link", MathView.css(link)).put("code", MathView.css(code)).put("line", MathView.css(line))
    }
    val shown = remember { arrayOf("") } // what the page shows now
    val ready = remember { booleanArrayOf(false) }
    fun send(w: WebView) {
        val key = text + colours
        if (!ready[0] || shown[0] == key) return
        shown[0] = key
        w.evaluateJavascript("show(${JSONObject.quote(text)}, $colours)", null)
    }
    AndroidView(
        factory = { c ->
            val main = Handler(Looper.getMainLooper())
            StillWeb(c).apply {
                settings.javaScriptEnabled = true
                settings.allowFileAccess = false
                settings.allowContentAccess = false
                settings.domStorageEnabled = false
                settings.setSupportZoom(false)
                settings.setSupportMultipleWindows(false)
                settings.mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
                if (android.os.Build.VERSION.SDK_INT >= 26) settings.safeBrowsingEnabled = false
                setBackgroundColor(android.graphics.Color.TRANSPARENT)
                isVerticalScrollBarEnabled = false
                isHorizontalScrollBarEnabled = false
                overScrollMode = android.view.View.OVER_SCROLL_NEVER
                isFocusable = false
                importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_YES
                addJavascriptInterface(object {
                    @JavascriptInterface
                    fun height(h: Int) { main.post { px = h } }
                }, "Kurooto")
                webViewClient = object : WebViewClient() {
                    override fun shouldInterceptRequest(view: WebView, req: WebResourceRequest) = MathView.serve(c, req.url)
                    override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest) = true
                    override fun onPageFinished(view: WebView, url: String?) {
                        ready[0] = true
                        send(view)
                    }
                    override fun onRenderProcessGone(view: WebView, detail: android.webkit.RenderProcessGoneDetail?): Boolean {
                        ready[0] = false // the formatter's process ended: an empty bubble rather than the app going down
                        return true
                    }
                }
                loadUrl(MathView.PAGE)
            }
        },
        update = { w -> send(w) },
        onRelease = { w -> w.destroy() },
        modifier = modifier.fillMaxWidth().height(if (px > 0) px.dp else 24.dp),
    )
}
