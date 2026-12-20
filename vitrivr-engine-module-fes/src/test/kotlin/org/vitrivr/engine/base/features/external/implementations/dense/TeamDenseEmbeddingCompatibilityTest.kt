package org.vitrivr.engine.base.features.external.implementations.dense

import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.*
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.features.dense.DenseRetriever
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryImageContent
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryTextContent
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.basics.Distance
import org.vitrivr.engine.core.model.query.proximity.ProximityQuery
import org.vitrivr.engine.core.model.retrievable.Ingested
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import java.awt.image.BufferedImage
import java.net.InetSocketAddress
import java.nio.charset.StandardCharsets
import java.nio.file.Path
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Actual team analyser/extractor and generated HTTP client against a loopback FES stub; no model inference.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class TeamDenseEmbeddingCompatibilityTest {
    private lateinit var server: HttpServer
    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private data class Call(val method: String, val path: String, val body: JsonObject?)
    private val calls = CopyOnWriteArrayList<Call>()
    private val batchedCounts = mutableMapOf<String, Int>()
    private var returnedDimensions = 512
    private val host: String get() = "http://127.0.0.1:${server.address.port}"

    @BeforeEach
    fun startFesStub() {
        server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/api/tasks/") { exchange ->
            val path = exchange.requestURI.path
            val raw = exchange.requestBody.use { it.readBytes().toString(StandardCharsets.UTF_8) }
            val body = raw.takeIf { it.isNotBlank() }?.let { Json.parseToJsonElement(it).jsonObject }
            calls.add(Call(exchange.requestMethod, path, body))
            val image = path.contains("image-embedding")
            val kind = if (image) "image" else "text"
            val batched = path.contains("/batched/")
            val result = if (exchange.requestMethod == "POST") {
                if (batched) batchedCounts[kind] = body!!.getValue(kind).jsonArray.size
                """{"id":"$kind","status":"complete"}"""
            } else {
                fun vector(index: Int) = List(returnedDimensions) { if (it == 0) ((if (image) 200 else 100) + index).toString() else "0" }.joinToString(",", "[", "]")
                val output = if (batched) (1..batchedCounts.getValue(kind)).joinToString(",", "[", "]") { """{"embedding":${vector(it)}}""" }
                else """{"embedding":${vector(1)}}"""
                """{"status":"complete","result":$output}"""
            }
            val bytes = result.toByteArray(StandardCharsets.UTF_8)
            exchange.responseHeaders.add("Content-Type", "application/json")
            exchange.sendResponseHeaders(200, bytes.size.toLong())
            exchange.responseBody.use { it.write(bytes) }
        }
        server.start()
    }

    @AfterEach
    fun stopFesStub() = server.stop(0)

    @Test
    fun `text and image retrieval keep distinct FES endpoints and original query configuration`() {
        val schema = schema()
        val analyser = DenseEmbedding()
        val field = schema.Field("clip", analyser, parameters())
        val context = context(schema, mapOf("limit" to "7", "returnDescriptor" to "true"))
        val text = "Une mère + son enfant — a woman holding a child."
        val textRetriever = analyser.newRetrieverForContent(field, mapOf("txt" to InMemoryTextContent(text)), context) as DenseRetriever<*>
        val imageRetriever = analyser.newRetrieverForContent(field, mapOf("img" to image()), context) as DenseRetriever<*>
        val textQuery = textRetriever.query as ProximityQuery<*>
        val imageQuery = imageRetriever.query as ProximityQuery<*>
        assertEquals(101f, (textQuery.value as Value.FloatVector).value.first())
        assertEquals(201f, (imageQuery.value as Value.FloatVector).value.first())
        assertEquals(Distance.COSINE, imageQuery.distance)
        assertEquals(7L, imageQuery.k)
        assertTrue(imageQuery.fetchVector)
        val posts = calls.filter { it.method == "POST" }
        assertEquals(listOf("/api/tasks/text-embedding/team_clip/jobs", "/api/tasks/image-embedding/team_clip/jobs"), posts.map { it.path })
        assertEquals(text, posts[0].body!!.getValue("text").jsonPrimitive.content)
        assertTrue(posts[1].body!!.getValue("image").jsonPrimitive.content.startsWith("data:image/png;base64,"))
    }

    @Test
    fun `ambiguous query inputs and incompatible model dimensions fail before search`() {
        val schema = schema()
        val analyser = DenseEmbedding()
        val field = schema.Field("clip", analyser, parameters())
        assertThrows(IllegalArgumentException::class.java) { analyser.newRetrieverForContent(field, emptyMap(), context(schema)) }
        assertThrows(IllegalArgumentException::class.java) {
            analyser.newRetrieverForContent(field, mapOf("txt" to InMemoryTextContent("painting"), "img" to image()), context(schema))
        }
        assertTrue(calls.isEmpty())
        returnedDimensions = 2
        val error = assertThrows(IllegalArgumentException::class.java) {
            analyser.newRetrieverForContent(field, mapOf("txt" to InMemoryTextContent("painting")), context(schema))
        }
        assertTrue(error.message!!.contains("expects 512"))
    }

    @Test
    fun `mixed batched ingestion retains each descriptor retrievable and modality association`() = runBlocking {
        val schema = schema()
        val analyser = DenseEmbedding()
        val field = schema.Field("clip", analyser, parameters())
        val first = Ingested(UUID(0, 1), "image", listOf(image(), InMemoryTextContent("first")), transient = true)
        val second = Ingested(UUID(0, 2), "image", listOf(image()), transient = true)
        val third = Ingested(UUID(0, 3), "text", listOf(InMemoryTextContent("third")), transient = true)
        val context = context(schema, mapOf("batchSize" to "3"))
        val results = analyser.newExtractor(field, input(first, second, third), context).toFlow(this).toList()
        val values = results.associate { item ->
            val descriptors = item.descriptors.filterIsInstance<FloatVectorDescriptor>()
            assertTrue(descriptors.all { it.retrievableId == item.id && it.field == field })
            item.id to descriptors.map { it.vector.value.first() }.toSet()
        }
        assertEquals(setOf(101f, 201f), values.getValue(first.id))
        assertEquals(setOf(202f), values.getValue(second.id))
        assertEquals(setOf(102f), values.getValue(third.id))
        assertEquals(4, results.sumOf { it.descriptors.size })
        assertEquals(setOf("/api/tasks/text-embedding/batched/team_clip/jobs", "/api/tasks/image-embedding/batched/team_clip/jobs"), calls.filter { it.method == "POST" }.map { it.path }.toSet())
    }

    private fun schema() = Schema("teamtest", Path.of("."), BlackholeConnection("teamtest", BlackholeConnectionProvider()))
    private fun parameters() = mapOf("host" to host, "model" to "team_clip", "length" to "512", "distance" to "COSINE", "timeoutMs" to "5000", "pollingIntervalMs" to "0", "retries" to "1")
    private fun context(schema: Schema, settings: Map<String, String> = emptyMap()) = Context(schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()), local = mapOf("clip" to settings))
    private fun image() = InMemoryImageContent(BufferedImage(2, 2, BufferedImage.TYPE_INT_RGB))
    private fun input(vararg values: Retrievable) = object : Operator.Nullary<Retrievable> {
        override val name = "input"
        override fun toFlow(scope: CoroutineScope): Flow<Retrievable> = flowOf(*values)
    }
}
