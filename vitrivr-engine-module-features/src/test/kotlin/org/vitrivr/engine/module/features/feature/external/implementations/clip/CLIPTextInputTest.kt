package org.vitrivr.engine.module.features.feature.external.implementations.clip

import com.sun.net.httpserver.HttpServer
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryTextContent
import org.vitrivr.engine.core.model.metamodel.Schema
import java.net.InetSocketAddress
import java.net.URLDecoder
import java.nio.charset.StandardCharsets
import java.nio.file.Path
import java.util.Base64
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Validates bad user input locally while preserving the original text transport.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class CLIPTextInputTest {
    private lateinit var server: HttpServer
    private val requests = CopyOnWriteArrayList<String>()
    private val host: String get() = "http://127.0.0.1:${server.address.port}"

    @BeforeEach
    fun startServer() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/extract/clip_text") { exchange ->
            requests.add(exchange.requestBody.use { it.readBytes().toString(StandardCharsets.UTF_8) })
            val response = List(512) { if (it == 0) "1.0" else "0.0" }.joinToString(",", "[", "]").toByteArray()
            exchange.responseHeaders.add("Content-Type", "application/json")
            exchange.sendResponseHeaders(200, response.size.toLong())
            exchange.responseBody.use { it.write(response) }
        }
        server.start()
    }

    @AfterEach
    fun stopServer() = server.stop(0)

    @ParameterizedTest
    @ValueSource(strings = ["", " \t\r\n", "\u00a0", "\u0085"])
    fun `blank text is rejected before external inference`(text: String) {
        val analyser = CLIP()
        val schema = schema()
        val field = schema.Field("iartclip", analyser, mapOf("host" to host))
        assertThrows(InvalidCLIPTextInputException::class.java) {
            analyser.newRetrieverForContent(field, mapOf("txt" to InMemoryTextContent(text)), context(schema))
        }
        assertTrue(requests.isEmpty(), "Invalid user input must not call the model service")
    }

    @Test
    fun `all upstream Python whitespace codepoints are rejected before inference`() {
        // CPython 3.11 str.isspace() reference used by the production bridge.
        val codepoints = (0x0009..0x000d) + (0x001c..0x0020) +
            listOf(0x0085, 0x00a0, 0x1680) + (0x2000..0x200a) +
            listOf(0x2028, 0x2029, 0x202f, 0x205f, 0x3000)
        val analyser = CLIP()
        val schema = schema()
        val field = schema.Field("iartclip", analyser, mapOf("host" to host))
        for (codepoint in codepoints) {
            assertThrows(InvalidCLIPTextInputException::class.java, {
                analyser.newRetrieverForContent(field, mapOf("txt" to InMemoryTextContent(codepoint.toChar().toString())), context(schema))
            }, "Whitespace U+%04X must be rejected locally".format(codepoint))
        }
        assertEquals(29, codepoints.size)
        assertTrue(requests.isEmpty())
    }

    @Test
    fun `nonblank UTF8 text retains whitespace punctuation and legacy encoding`() {
        val text = "  Une mère\u0085 + son enfant — a woman holding a child.\n"
        val analyser = CLIP()
        val schema = schema()
        val field = schema.Field("iartclip", analyser, mapOf("host" to host))
        analyser.newRetrieverForContent(field, mapOf("txt" to InMemoryTextContent(text)), context(schema))

        assertEquals(1, requests.size)
        val dataUrl = URLDecoder.decode(requests.single().removePrefix("data="), StandardCharsets.UTF_8)
        assertTrue(dataUrl.startsWith("data:text/plain;charset=utf-8,"))
        val received = Base64.getDecoder().decode(dataUrl.substringAfter(',')).toString(StandardCharsets.UTF_8)
        assertEquals(text, received, "Validation must not normalize a nonblank query before the original tokenizer")
    }

    private fun schema() = Schema("test", Path.of("."), BlackholeConnection("test", BlackholeConnectionProvider()))

    private fun context(schema: Schema) = Context(schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()))
}
