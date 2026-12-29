package org.vitrivr.engine.module.features.feature.external.implementations.clip

import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryImageContent
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.retrievable.Ingested
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.TerminalRetrievable
import org.vitrivr.engine.core.model.retrievable.attributes.SourceAttribute
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.source.file.FileSource
import org.vitrivr.engine.core.source.file.MimeType
import java.awt.Color
import java.awt.color.ColorSpace
import java.awt.color.ICC_Profile
import java.awt.image.BufferedImage
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.InetSocketAddress
import java.net.URLDecoder
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.Path
import java.util.Base64
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList
import javax.imageio.ImageIO

/**
 * Regression tests of actual HTTP transport, extractor selection and legacy behavior.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class CLIPSourceInputTest {
    @TempDir
    lateinit var temporary: Path

    private lateinit var server: HttpServer
    private val requests = CopyOnWriteArrayList<String>()
    private val host: String get() = "http://127.0.0.1:${server.address.port}"

    @BeforeEach
    fun startServer() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/extract/clip_image") { exchange ->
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

    @Test
    fun `source field sends exact encoded JPEG including ICC without ImageContent`() = runBlocking {
        val original = jpegWithIcc()
        val path = temporary.resolve("profile.jpg")
        Files.write(path, original)
        val retrievable = ingested(source = FileSource(path = path, mimeType = MimeType.JPG))
        val analyser = CLIP()
        val schema = schema()
        val field = schema.Field("iartclip", analyser, mapOf("host" to host, "imageInput" to "source"))
        val output = analyser.newExtractor(field, input(retrievable), context(schema)).toFlow(this).toList().single()

        assertTrue(retrievable.content.isEmpty())
        assertEquals(1, requests.size)
        val dataUrl = requestDataUrl()
        assertTrue(dataUrl.startsWith("data:image/jpeg;base64,"))
        assertArrayEquals(original, Base64.getDecoder().decode(dataUrl.substringAfter(',')))
        assertArrayEquals(original, Files.readAllBytes(path))
        assertEquals(512, output.descriptors.filterIsInstance<FloatVectorDescriptor>().single().vector.value.size)
    }

    @Test
    fun `default content mode retains decoded PNG transport even when a source exists`() = runBlocking {
        val original = jpegWithIcc()
        val path = temporary.resolve("profile.jpg")
        Files.write(path, original)
        val decoded = BufferedImage(3, 2, BufferedImage.TYPE_INT_RGB)
        decoded.setRGB(0, 0, Color.GREEN.rgb)
        val retrievable = ingested(FileSource(path = path, mimeType = MimeType.JPG), InMemoryImageContent(decoded))
        val analyser = CLIP()
        val schema = schema()
        val output = analyser.newExtractor("clip", input(retrievable), context(schema)).toFlow(this).toList().single()

        assertEquals(1, requests.size)
        val dataUrl = requestDataUrl()
        assertTrue(dataUrl.startsWith("data:image/png;base64,"))
        val bytes = Base64.getDecoder().decode(dataUrl.substringAfter(','))
        assertFalse(original.contentEquals(bytes))
        assertEquals(Color.GREEN.rgb, ImageIO.read(ByteArrayInputStream(bytes)).getRGB(0, 0))
        assertEquals(1, output.descriptors.size)
    }

    @Test
    fun `source context mode rejects missing source instead of falling back to content`() {
        val image = InMemoryImageContent(BufferedImage(2, 2, BufferedImage.TYPE_INT_RGB))
        val schema = schema()
        val extractor = CLIP().newExtractor("iartclip", input(ingested(content = image)), context(schema, "source"))
        val error = assertThrows(IllegalArgumentException::class.java) {
            runBlocking { extractor.toFlow(this).toList() }
        }
        assertTrue(error.message!!.contains("SourceAttribute"))
        assertTrue(requests.isEmpty())
    }

    @Test
    fun `source mode skips non-image sources and stream terminal`() = runBlocking {
        val path = temporary.resolve("video.mp4")
        Files.writeString(path, "non-image source is not decoded")
        val retrievable = ingested(FileSource(path = path, mimeType = MimeType.MP4))
        val schema = schema()
        val output = CLIP().newExtractor("iartclip", input(retrievable, TerminalRetrievable), context(schema, "source"))
            .toFlow(this).toList()
        assertEquals(listOf(retrievable, TerminalRetrievable), output)
        assertTrue(requests.isEmpty())
    }

    @Test
    fun `unknown image input mode is rejected during extractor construction`() {
        val analyser = CLIP()
        val schema = schema()
        val field = schema.Field("iartclip", analyser, mapOf("host" to host, "imageInput" to "srgb"))
        assertThrows(IllegalArgumentException::class.java) {
            analyser.newExtractor(field, input(TerminalRetrievable), context(schema))
        }
        assertThrows(IllegalArgumentException::class.java) {
            analyser.newExtractor("iartclip", input(TerminalRetrievable), context(schema, "srgb"))
        }
    }

    @Test
    fun `empty source is rejected without an HTTP request`() {
        val path = temporary.resolve("empty.png")
        Files.write(path, byteArrayOf())
        assertThrows(IllegalArgumentException::class.java) {
            CLIP.analyseSource(FileSource(path = path, mimeType = MimeType.PNG), host)
        }
        assertTrue(requests.isEmpty())
    }

    private fun schema() = Schema("test", temporary, BlackholeConnection("test", BlackholeConnectionProvider()))

    private fun context(schema: Schema, imageInput: String? = null): Context {
        val settings = mutableMapOf("host" to host)
        if (imageInput != null) settings["imageInput"] = imageInput
        return Context(schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()), local = mapOf("clip" to settings, "iartclip" to settings))
    }

    private fun input(vararg values: Retrievable) = object : Operator.Nullary<Retrievable> {
        override val name = "source"
        override fun toFlow(scope: CoroutineScope): Flow<Retrievable> = flowOf(*values)
    }

    private fun ingested(source: FileSource? = null, content: InMemoryImageContent? = null) = Ingested(
        UUID.randomUUID(), "SOURCE:IMAGE", content = listOfNotNull(content),
        attributes = if (source == null) emptySet() else setOf(SourceAttribute(source)), transient = true
    )

    private fun requestDataUrl(): String = URLDecoder.decode(requests.single().removePrefix("data="), StandardCharsets.UTF_8)

    /** Valid JPEG with an APP2 ICC profile; its compressed image bytes remain opaque to transport. */
    private fun jpegWithIcc(): ByteArray {
        val pixels = BufferedImage(3, 2, BufferedImage.TYPE_INT_RGB)
        pixels.setRGB(0, 0, Color.RED.rgb)
        val encoded = ByteArrayOutputStream().also { ImageIO.write(pixels, "jpeg", it) }.toByteArray()
        val profile = ICC_Profile.getInstance(ColorSpace.CS_LINEAR_RGB).data
        val payload = "ICC_PROFILE\u0000".toByteArray(StandardCharsets.US_ASCII) + byteArrayOf(1, 1) + profile
        val length = payload.size + 2
        return encoded.copyOfRange(0, 2) + byteArrayOf(0xff.toByte(), 0xe2.toByte(), (length ushr 8).toByte(), length.toByte()) + payload + encoded.copyOfRange(2, encoded.size)
    }
}
