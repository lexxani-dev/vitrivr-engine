package org.vitrivr.engine.server.api.rest.handlers

import io.javalin.Javalin
import kotlinx.serialization.json.*
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.vitrivr.engine.base.features.external.implementations.iart.IartClassification
import org.vitrivr.engine.core.config.pipeline.execution.ExecutionServer
import org.vitrivr.engine.core.database.AbstractConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.database.descriptor.DescriptorReader
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.query.fulltext.IartTagTextQuery
import org.vitrivr.engine.core.model.retrievable.Retrieved
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.server.api.rest.KotlinxJsonMapper
import org.vitrivr.engine.server.api.rest.model.ErrorStatus
import org.vitrivr.engine.server.api.rest.model.ErrorStatusException
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.nio.file.Path
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Real HTTP handler/parser/analyser coverage with a controlled descriptor reader, not model inference or PostgreSQL.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartTagQueryApiTest {
    private lateinit var server: Javalin
    private lateinit var connection: StoredTagsConnection

    @BeforeEach
    @Suppress("UNCHECKED_CAST")
    fun startServer() {
        connection = StoredTagsConnection()
        val schema = Schema("test", Path.of("."), connection)
        schema.addField("iarttags", IartClassification() as Analyser<ContentElement<*>, Descriptor<*>>,
            mapOf("host" to "http://127.0.0.1:1", "tagSearchLimit" to "2"))
        val field = schema["iarttags"]!! as Schema.Field<*, IartLabelDescriptor>
        connection.tags.addAll(listOf(
            tag(field, 1, 101, "abstract art", "IconclassCLIPClassifier", 0, 0.25f),
            tag(field, 1, 102, "abstract painting", "IconclassCLIPClassifier", 1, 0.75f),
            tag(field, 1, 103, "abstract", "KaggleResnetClassifier", 0, 0.85f),
            tag(field, 2, 104, "landscape", "IconclassCLIPClassifier", 0, 0.9f),
            tag(field, 3, 105, "abstract", "KaggleResnetClassifier", 0, 0.5f)
        ))
        val executor = ExecutionServer()
        server = Javalin.create { it.jsonMapper(KotlinxJsonMapper) }
            .post("/api/test/query") { ctx -> executeQuery(ctx, schema, executor) }
            .exception(ErrorStatusException::class.java) { error, ctx -> ctx.status(error.statusCode).json(error.error) }
            .exception(Exception::class.java) { _, ctx -> ctx.status(500).json(ErrorStatus("Internal Server Error")) }
            .start(0)
    }

    @AfterEach
    fun stopServer() { server.stop() }

    @Test
    fun `native aliased TEXT search returns distinct images and every matching original tag`() {
        val response = query("AbStRaCt")
        assertEquals(200, response.statusCode(), response.body())
        val results = results(response)
        assertEquals(listOf(UUID(0, 1).toString(), UUID(0, 3).toString()), results.map { it.jsonObject["id"]!!.jsonPrimitive.content })
        val first = results.first().jsonObject
        assertEquals(0.0, first["score"]!!.jsonPrimitive.double, "Original classifier confidence is not a predicate relevance score")
        val matches = first["tagMatches"]!!.jsonArray
        assertEquals(3, matches.size, "Multiple matching descriptors must not disappear in a flat map")
        assertEquals(listOf("abstract art", "abstract painting", "abstract"), matches.map { it.jsonObject["values"]!!.jsonObject["label"]!!.jsonPrimitive.content })
        assertEquals(listOf(0.25f, 0.75f, 0.85f), matches.map { it.jsonObject["values"]!!.jsonObject["confidence"]!!.jsonPrimitive.float })
        for (match in matches) {
            assertEquals("iarttags", match.jsonObject["field"]!!.jsonPrimitive.content)
            val values = match.jsonObject["values"]!!.jsonObject
            assertEquals("original-revision", values["source_revision"]!!.jsonPrimitive.content)
            assertEquals("original-plugin", values["plugin"]!!.jsonPrimitive.content)
            assertEquals("0.1", values["version"]!!.jsonPrimitive.content)
            assertEquals("concept", values["concept_type"]!!.jsonPrimitive.content)
            assertTrue(match.jsonObject.containsKey("id"))
        }
        val recorded = connection.queries.single()
        assertEquals("AbStRaCt", recorded.text)
        assertEquals(2, recorded.limit, "Schema default tagSearchLimit must be respected")
        assertNull(recorded.classifier)
        assertTrue(first.containsKey("descriptors"), "Legacy flat descriptor response is unchanged")
    }

    @Test
    fun `operation alias applies classifier and image limit before serialization`() {
        val response = query("abstract", mapOf("classifier" to "KaggleResnetClassifier", "limit" to "1"), field = "iarttags.label")
        assertEquals(200, response.statusCode(), response.body())
        val output = results(response).single().jsonObject
        assertEquals(UUID(0, 1).toString(), output["id"]!!.jsonPrimitive.content)
        val values = output["tagMatches"]!!.jsonArray.single().jsonObject["values"]!!.jsonObject
        assertEquals("KaggleResnetClassifier", values["classifier"]!!.jsonPrimitive.content)
        assertEquals(0.85f, values["confidence"]!!.jsonPrimitive.float)
        assertEquals(1, connection.queries.single().limit)
        assertEquals("KaggleResnetClassifier", connection.queries.single().classifier)
    }

    @Test
    fun `partial label matches work and no match is a successful empty result`() {
        assertEquals(2, results(query("strac")).size)
        val response = query("no-such-label")
        assertEquals(200, response.statusCode())
        assertTrue(results(response).isEmpty())
    }

    @ParameterizedTest
    @ValueSource(strings = ["", " \t\r\n", "\u0085", "\u0000"])
    fun `invalid text returns 400 without touching the descriptor reader`(text: String) {
        assertEquals(400, query(text).statusCode())
        assertTrue(connection.queries.isEmpty())
    }

    @ParameterizedTest
    @ValueSource(strings = ["0", "-1", "1001", "invalid", "2147483648"])
    fun `invalid result limits return 400`(limit: String) {
        assertEquals(400, query("abstract", mapOf("limit" to limit)).statusCode())
        assertTrue(connection.queries.isEmpty())
    }

    @ParameterizedTest
    @ValueSource(strings = ["", "UnknownClassifier", "kaggleresnetclassifier", " KaggleResnetClassifier"])
    fun `unknown or malformed classifier filter returns 400`(classifier: String) {
        assertEquals(400, query("abstract", mapOf("classifier" to classifier)).statusCode())
        assertTrue(connection.queries.isEmpty())
    }

    @Test
    fun `oversized text and unsupported attributes return 400`() {
        assertEquals(400, query("a".repeat(4097)).statusCode())
        assertEquals(400, query("abstract", field = "iarttags.confidence").statusCode())
        assertEquals(400, query("abstract", field = "iarttags.label.other").statusCode())
        assertTrue(connection.queries.isEmpty())
    }

    @Test
    fun `missing mixed descriptor and wrong content inputs are rejected before conversion`() {
        val inputs = buildJsonObject {
            putJsonObject("text") { put("type", "TEXT"); put("data", "abstract") }
            putJsonObject("image") { put("type", "IMAGE"); put("data", "not base64") }
            putJsonObject("string") { put("type", "STRING"); put("data", "abstract") }
            putJsonObject("descriptor") { put("type", "FLOAT"); put("data", 0.5) }
        }
        for (refs in listOf(emptyMap(), mapOf("a" to "missing"), mapOf("a" to "image"), mapOf("a" to "string"), mapOf("a" to "descriptor"), mapOf("a" to "text", "b" to "image"), mapOf("a" to "text", "b" to "text"))) {
            val response = post(body(inputs, refs))
            assertEquals(400, response.statusCode(), response.body())
        }
        assertTrue(connection.queries.isEmpty())
    }

    @Test
    fun `unrelated unknown field retains the existing error mapping`() {
        assertEquals(500, query("abstract", field = "missingfield").statusCode())
    }

    private fun query(text: String, parameters: Map<String, String> = emptyMap(), field: String = "iarttags") = post(body(
        buildJsonObject { putJsonObject("text") { put("type", "TEXT"); put("data", text) } },
        mapOf("q" to "text"), parameters, field
    ))

    private fun body(inputs: JsonObject, refs: Map<String, String>, parameters: Map<String, String> = emptyMap(), field: String = "iarttags") = buildJsonObject {
        put("inputs", inputs)
        putJsonObject("operations") { putJsonObject("search") {
            put("field", field)
            putJsonObject("inputs") { for ((key, value) in refs) put(key, value) }
            putJsonObject("parameters") { for ((key, value) in parameters) put(key, value) }
        } }
        put("output", "search")
    }.toString()

    private fun post(body: String): HttpResponse<String> = HttpClient.newHttpClient().send(
        HttpRequest.newBuilder(URI("http://127.0.0.1:${server.port()}/api/test/query"))
            .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build(),
        HttpResponse.BodyHandlers.ofString()
    )

    private fun results(response: HttpResponse<String>) = Json.parseToJsonElement(response.body()).jsonObject["retrievables"]!!.jsonArray

    private fun tag(field: Schema.Field<*, IartLabelDescriptor>, image: Long, id: Long, label: String, classifier: String, position: Int, confidence: Float) = IartLabelDescriptor(
        UUID(0, id), UUID(0, image), mapOf(
            "label" to Value.Text(label), "confidence" to Value.Float(confidence), "classifier" to Value.String(classifier),
            "plugin" to Value.String("original-plugin"), "version" to Value.String("0.1"), "concept_type" to Value.String("concept"),
            "source_revision" to Value.String("original-revision"), "position" to Value.Int(position)
        ), field
    )

    /**
     * Controlled descriptor-reader fixture for HTTP query regression tests.
     *
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class StoredTagsConnection : AbstractConnection("test", BlackholeConnectionProvider()) {
        private val delegate = BlackholeConnection("test", BlackholeConnectionProvider())
        val tags = mutableListOf<IartLabelDescriptor>()
        val queries = CopyOnWriteArrayList<IartTagTextQuery>()
        override fun <T> withTransaction(action: () -> T): T = action()
        override fun getRetrievableInitializer() = delegate.getRetrievableInitializer()
        override fun getRetrievableReader() = delegate.getRetrievableReader()
        override fun getRetrievableWriter() = delegate.getRetrievableWriter()
        override fun description() = "controlled native-tag HTTP test reader"
        override fun close() = delegate.close()
        override fun <D : Descriptor<*>> getDescriptorReader(field: Schema.Field<*, D>): DescriptorReader<D> = object : DescriptorReader<D> by delegate.getDescriptorReader(field) {
            override fun queryAndJoin(query: Query): Sequence<Retrieved> {
                check(query is IartTagTextQuery)
                queries.add(query)
                return tags.filter { it.label.value.contains(query.text, ignoreCase = true) &&
                    (query.classifier == null || (it.values()["classifier"] as Value.String).value == query.classifier) }
                    .groupBy { it.retrievableId!! }.toSortedMap(compareBy { it.toString() })
                    .entries.take(query.limit).map { (id, matching) -> Retrieved(id, "SOURCE:IMAGE", descriptors = matching.toSet()) }.asSequence()
            }
        }
    }
}
