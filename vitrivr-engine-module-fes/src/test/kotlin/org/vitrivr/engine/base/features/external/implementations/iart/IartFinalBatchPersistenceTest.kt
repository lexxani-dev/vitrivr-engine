package org.vitrivr.engine.base.features.external.implementations.iart

import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.*
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.io.TempDir
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.vitrivr.engine.base.features.external.api.IartClassificationApi
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.AbstractConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.database.descriptor.DescriptorWriter
import org.vitrivr.engine.core.features.AbstractBatchedExtractor
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryImageContent
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.retrievable.Ingested
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.TerminalRetrievable
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.operators.retrieve.Retriever
import org.vitrivr.engine.core.operators.sinks.DefaultSink
import java.awt.image.BufferedImage
import java.net.InetSocketAddress
import java.nio.file.Path
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList

/**
 * Lifecycle regression using the actual iART transport/extractor and controlled HTTP responses, not model inference.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartFinalBatchPersistenceTest {
    @TempDir lateinit var temporary: Path

    @ParameterizedTest
    @ValueSource(ints = [4, 6])
    fun `default team final batch persists all original classifier responses before sink completion`(count: Int) = runBlocking {
        val requests = CopyOnWriteArrayList<String>()
        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/classify") { exchange ->
            val request = Json.parseToJsonElement(exchange.requestBody.use { it.readBytes().decodeToString() }).jsonObject
            val classifier = request.getValue("classifier").jsonPrimitive.content
            check(request.getValue("image").jsonPrimitive.content.startsWith("data:image/png;base64,"))
            requests.add(classifier)
            val response = buildJsonObject {
                put("classifier", classifier)
                put("plugin", "fixture_" + classifier)
                put("version", "0.1")
                put("indexer_revision", IartClassificationApi.SOURCE_REVISION)
                putJsonArray("concepts") {
                    addJsonObject { put("label", "unchanged " + classifier); put("type", "fixture"); put("score", 0.625) }
                }
            }.toString().toByteArray()
            exchange.responseHeaders.add("Content-Type", "application/json")
            exchange.sendResponseHeaders(200, response.size.toLong())
            exchange.responseBody.use { it.write(response) }
        }
        server.start()
        try {
            val connection = RecordingConnection()
            val schema = Schema("test", temporary, connection)
            val context = Context(schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()), local = mapOf(
                "team" to mapOf("batchSize" to "5"),
                "iarttags" to mapOf("host" to "http://127.0.0.1:${server.address.port}", "timeoutMs" to "5000", "retries" to "1")
            ))
            val values = List(count) {
                Ingested(UUID.randomUUID(), "SOURCE:IMAGE", listOf(InMemoryImageContent(BufferedImage(2, 2, BufferedImage.TYPE_INT_RGB))), transient = true)
            }
            val input = object : Operator.Nullary<Retrievable> {
                override val name = "input"
                override fun toFlow(scope: CoroutineScope): Flow<Retrievable> = flowOf(*(values + TerminalRetrievable).toTypedArray())
            }
            val team = ProbeAnalyser()
            val upstream = team.newExtractor(schema.Field("team", team), input, context)
            val iart = IartClassification()
            val downstream = iart.newExtractor(schema.Field("iarttags", iart), upstream, context)
            DefaultSink(downstream, "output").toFlow(this).collect()

            val tags = connection.writes.filterIsInstance<IartLabelDescriptor>()
            assertEquals(count * 5, requests.size, "Every image must reach all five downstream classifiers")
            assertEquals(count * 5, tags.size, "All returned concepts must be persisted before sink completion")
            assertEquals(tags.size, tags.map { it.id }.toSet().size, "No duplicate persistence")
            assertEquals(count, connection.writes.filterIsInstance<FloatVectorDescriptor>().size)
            for (value in values) {
                val labels = tags.filter { it.retrievableId == value.id }
                assertEquals(IartClassificationApi.CLASSIFIERS.toSet(), labels.map { (it.values().getValue("classifier") as Value.String).value }.toSet())
                assertTrue(labels.all { it.confidence.value == 0.625f && it.label.value.startsWith("unchanged ") })
                assertTrue(labels.all { (it.values().getValue("source_revision") as Value.String).value == IartClassificationApi.SOURCE_REVISION })
                assertTrue(labels.all { (it.values().getValue("position") as Value.Int).value == 0 })
            }
        } finally {
            server.stop(0)
        }
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class ProbeAnalyser : Analyser<ImageContent, FloatVectorDescriptor> {
        override val contentClasses = setOf(ImageContent::class)
        override val descriptorClass = FloatVectorDescriptor::class
        override fun prototype(field: Schema.Field<*, *>) = FloatVectorDescriptor(vector = Value.FloatVector(floatArrayOf(0f)))
        override fun newExtractor(field: Schema.Field<ImageContent, FloatVectorDescriptor>, input: Operator<out Retrievable>, context: Context): Extractor<ImageContent, FloatVectorDescriptor> = ProbeExtractor(input, this, field, context)
        override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context): Extractor<ImageContent, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForQuery(field: Schema.Field<ImageContent, FloatVectorDescriptor>, query: Query, context: Context): Retriever<ImageContent, FloatVectorDescriptor> = throw UnsupportedOperationException()
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class ProbeExtractor(input: Operator<out Retrievable>, analyser: ProbeAnalyser, field: Schema.Field<ImageContent, FloatVectorDescriptor>, context: Context) : AbstractBatchedExtractor<ImageContent, FloatVectorDescriptor>(input, analyser, field, context) {
        override fun extract(batch: List<Retrievable>) = batch.map { listOf(FloatVectorDescriptor(retrievableId = it.id, vector = Value.FloatVector(floatArrayOf(1f)), field = field)) }
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class RecordingConnection : AbstractConnection("test", BlackholeConnectionProvider()) {
        private val delegate = BlackholeConnection("test", BlackholeConnectionProvider())
        val writes = mutableListOf<Descriptor<*>>()
        override fun <T> withTransaction(action: () -> T): T = action()
        override fun getRetrievableInitializer() = delegate.getRetrievableInitializer()
        override fun getRetrievableReader() = delegate.getRetrievableReader()
        override fun getRetrievableWriter() = delegate.getRetrievableWriter()
        override fun description() = "recording lifecycle test connection"
        override fun close() = delegate.close()
        override fun <D : Descriptor<*>> getDescriptorWriter(field: Schema.Field<*, D>): DescriptorWriter<D> = object : DescriptorWriter<D> by delegate.getDescriptorWriter(field) {
            override fun addAll(items: Iterable<D>): Boolean { writes.addAll(items.toList()); return true }
        }
    }
}
