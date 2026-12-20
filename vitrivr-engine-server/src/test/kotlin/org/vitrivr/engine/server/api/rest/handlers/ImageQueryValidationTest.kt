package org.vitrivr.engine.server.api.rest.handlers

import io.javalin.Javalin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.flowOf
import kotlinx.serialization.json.JsonPrimitive
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.vitrivr.engine.core.config.pipeline.execution.ExecutionServer
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.Retrieved
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.operators.retrieve.Retriever
import org.vitrivr.engine.server.api.rest.KotlinxJsonMapper
import org.vitrivr.engine.server.api.rest.model.ErrorStatus
import org.vitrivr.engine.server.api.rest.model.ErrorStatusException
import java.awt.image.BufferedImage
import java.io.ByteArrayOutputStream
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.nio.file.Path
import java.util.Base64
import java.util.UUID
import javax.imageio.ImageIO

/**
 * Real HTTP handler/parser/image decoding with a recording retriever; no external models or database.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class ImageQueryValidationTest {
    private lateinit var server: Javalin
    private lateinit var analyser: RecordingImageAnalyser

    @BeforeEach
    @Suppress("UNCHECKED_CAST")
    fun startServer() {
        analyser = RecordingImageAnalyser()
        val schema = Schema("test", Path.of("."), BlackholeConnection("test", BlackholeConnectionProvider()))
        schema.addField("clip", analyser as Analyser<ContentElement<*>, Descriptor<*>>)
        val executor = ExecutionServer()
        server = Javalin.create { it.jsonMapper(KotlinxJsonMapper) }
            .post("/api/test/query") { ctx -> executeQuery(ctx, schema, executor) }
            .exception(ErrorStatusException::class.java) { error, ctx -> ctx.status(error.statusCode).json(error.error) }
            .exception(Exception::class.java) { _, ctx -> ctx.status(500).json(ErrorStatus("Internal Server Error")) }
            .start(0)
    }

    @AfterEach
    fun stopServer() { server.stop() }

    @ParameterizedTest
    @ValueSource(strings = ["", "data:image/png;base64,", "data:image/png;base64,!!!", "data:image/png;base64,aGVsbG8="])
    fun `malformed or empty encoded image returns bad request`(data: String) {
        val response = query(data)
        assertEquals(400, response.statusCode())
        assertTrue(response.body().contains("Invalid image input"))
        assertNull(analyser.receivedImage, "Invalid bytes must not reach retrieval")
    }

    @Test
    fun `truncated image bytes return bad request`() {
        val signature = byteArrayOf(0x89.toByte(), 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a)
        val response = query("data:image/png;base64," + Base64.getEncoder().encodeToString(signature))
        assertEquals(400, response.statusCode())
        assertNull(analyser.receivedImage)
    }

    @ParameterizedTest
    @ValueSource(booleans = [true, false])
    fun `valid image data URL and raw base64 preserve retrieval and decoded pixels`(dataUrl: Boolean) {
        val response = query(validImage(dataUrl))
        assertEquals(200, response.statusCode())
        assertTrue(response.body().contains(RESULT_ID.toString()))
        assertNotNull(analyser.receivedImage)
        val image = analyser.receivedImage!!
        assertEquals(3, image.width)
        assertEquals(2, image.height)
        assertEquals(0xff123456.toInt(), image.content.getRGB(1, 1))
    }

    @Test
    fun `unrelated analyser errors are not mapped to malformed input`() {
        analyser.fail = true
        val response = query(validImage(true))
        assertEquals(500, response.statusCode())
        assertNotNull(analyser.receivedImage)
    }

    private fun validImage(dataUrl: Boolean): String {
        val image = BufferedImage(3, 2, BufferedImage.TYPE_INT_RGB)
        image.setRGB(1, 1, 0xff123456.toInt())
        val bytes = ByteArrayOutputStream().also { assertTrue(ImageIO.write(image, "png", it)) }.toByteArray()
        return (if (dataUrl) "data:image/png;base64," else "") + Base64.getEncoder().encodeToString(bytes)
    }

    private fun query(data: String): HttpResponse<String> {
        val body = """{"inputs":{"img":{"type":"IMAGE","data":${JsonPrimitive(data)}}},"operations":{"search":{"field":"clip","inputs":{"img":"img"}}},"output":"search"}"""
        val request = HttpRequest.newBuilder(URI("http://127.0.0.1:${server.port()}/api/test/query"))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body)).build()
        return HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString())
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class RecordingImageAnalyser : Analyser<ImageContent, FloatVectorDescriptor> {
        var receivedImage: ImageContent? = null
        var fail = false
        override val contentClasses = setOf(ImageContent::class)
        override val descriptorClass = FloatVectorDescriptor::class
        override fun prototype(field: Schema.Field<*, *>) = FloatVectorDescriptor(vector = Value.FloatVector(floatArrayOf(0f)))
        override fun newExtractor(field: Schema.Field<ImageContent, FloatVectorDescriptor>, input: Operator<out Retrievable>, context: Context): Extractor<ImageContent, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context): Extractor<ImageContent, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForQuery(field: Schema.Field<ImageContent, FloatVectorDescriptor>, query: Query, context: Context): Retriever<ImageContent, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForContent(field: Schema.Field<ImageContent, FloatVectorDescriptor>, content: Map<String, ImageContent>, context: Context): Retriever<ImageContent, FloatVectorDescriptor> {
            receivedImage = content.values.single()
            if (fail) throw IllegalArgumentException("Unrelated analyser failure")
            return object : Retriever<ImageContent, FloatVectorDescriptor> {
                override val field = field
                override fun toFlow(scope: CoroutineScope) = flowOf(Retrieved(RESULT_ID, "SOURCE:IMAGE"))
            }
        }
    }

    companion object {
        private val RESULT_ID = UUID.fromString("067217c4-67d1-4359-8629-6303a43b18c7")
    }
}