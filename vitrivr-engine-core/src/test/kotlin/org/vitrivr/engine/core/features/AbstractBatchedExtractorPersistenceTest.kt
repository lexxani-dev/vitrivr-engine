package org.vitrivr.engine.core.features

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.withTimeout
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.AbstractConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.database.descriptor.DescriptorWriter
import org.vitrivr.engine.core.model.content.element.TextContent
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryTextContent
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.retrievable.Ingested
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.TerminalRetrievable
import org.vitrivr.engine.core.model.retrievable.attributes.DescriptorAuthorAttribute
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.operators.retrieve.Retriever
import org.vitrivr.engine.core.operators.sinks.DefaultSink
import java.nio.file.Path
import java.util.UUID
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * Exercises the team batch writer with multiple descriptors and a partial final batch.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class AbstractBatchedExtractorPersistenceTest {
    @TempDir lateinit var temporary: Path

    @Test
    fun `field batches persist each generated descriptor once and retain provenance`() = runBlocking {
        val connection = RecordingConnection()
        val schema = Schema("test", temporary, connection)
        val analyser = ProbeAnalyser()
        val field = schema.Field("probe", analyser)
        val context = context(schema, batchSize = 2)
        val firstId = UUID.randomUUID()
        val existing = FloatVectorDescriptor(retrievableId = firstId, vector = Value.FloatVector(floatArrayOf(-1f)))
        val values = listOf(
            Ingested(firstId, "SOURCE:TEXT", listOf(InMemoryTextContent("first")), setOf(existing), transient = true),
            ingested("second"), ingested("third")
        )
        val output = analyser.newExtractor(field, input(*values.toTypedArray()), context).toFlow(this).toList()
        val written = connection.writes.flatten()

        assertEquals(listOf(4, 2), connection.writes.map { it.size }, "Exactly one write per full/tail batch")
        assertEquals(1, connection.writerRequests, "The field writer is obtained lazily and reused")
        assertEquals(6, written.size)
        assertEquals(6, written.map { it.id }.toSet().size, "No duplicate descriptor persistence")
        assertFalse(written.any { it.id == existing.id }, "Pre-existing descriptors are not inserted again")
        assertEquals(values.map { it.id }, output.map { it.id })
        assertTrue(output.first().descriptors.any { it.id == existing.id })
        output.forEach { result ->
            val authors = result.attributes.filterIsInstance<DescriptorAuthorAttribute>().single()
            val generated = result.descriptors.filter { it.id != existing.id }
            assertEquals(2, generated.size)
            assertEquals(generated.map { it.id }.toSet(), authors.getDescriptorIds("probe"))
            assertTrue(generated.all { it.retrievableId == result.id })
        }
    }

    @Test
    fun `unbound pipeline extraction attaches descriptors without obtaining a writer`() = runBlocking {
        val connection = RecordingConnection()
        val schema = Schema("test", temporary, connection)
        val value = ingested("pipeline")
        val output = ProbeAnalyser().newExtractor("probe", input(value), context(schema, 1))
            .toFlow(this).toList().single()
        assertEquals(2, output.descriptors.size)
        assertEquals(0, connection.writerRequests)
        assertTrue(connection.writes.isEmpty())
    }

    @Test
    fun `unmatched inputs and stream terminal do not create an empty write`() = runBlocking {
        val connection = RecordingConnection()
        val schema = Schema("test", temporary, connection)
        val analyser = ProbeAnalyser()
        val field = schema.Field("probe", analyser)
        val unmatched = Ingested(UUID.randomUUID(), "SOURCE:TEXT", transient = true)
        val output = analyser.newExtractor(field, input(unmatched, TerminalRetrievable), context(schema, 2))
            .toFlow(this).toList()
        assertEquals(listOf(unmatched, TerminalRetrievable), output)
        assertEquals(0, connection.writerRequests)
        assertTrue(connection.writes.isEmpty())
    }

    @ParameterizedTest
    @CsvSource("5, 0", "5, 4", "5, 5", "5, 6", "5, 9", "5, 10", "256, 4", "1, 4")
    fun `terminal follows every persisted item including partial batches`(batchSize: Int, count: Int) = runBlocking {
        val connection = RecordingConnection()
        val schema = Schema("test", temporary, connection)
        val analyser = ProbeAnalyser()
        val values = List(count) { ingested("image-$it") }
        val output = analyser.newExtractor(schema.Field("probe", analyser), input(*(values + TerminalRetrievable).toTypedArray()), context(schema, batchSize))
            .toFlow(this).toList()

        assertEquals(values.map { it.id }, output.dropLast(1).map { it.id }, "A terminal must not overtake a pending tail batch")
        assertSame(TerminalRetrievable, output.last())
        assertEquals(1, output.count { it === TerminalRetrievable })
        assertEquals(count * 2, connection.writes.flatten().size)
        assertEquals(count * 2, connection.writes.flatten().map { it.id }.toSet().size)
    }

    @ParameterizedTest
    @CsvSource("0", "4", "5", "6", "9", "10")
    fun `default team batches reach downstream extraction before the real sink completes`(count: Int) = runBlocking {
        val connection = RecordingConnection()
        val schema = Schema("test", temporary, connection)
        val analyser = ProbeAnalyser()
        val values = List(count) { ingested("image-$it") }
        val context = context(schema, batchSize = 5)
        val upstream = analyser.newExtractor(schema.Field("upstream", analyser), input(*(values + TerminalRetrievable).toTypedArray()), context)
        val downstream = analyser.newExtractor(schema.Field("downstream", analyser), upstream, context)
        val observed = mutableListOf<Retrievable>()
        val tap = object : Operator.Unary<Retrievable, Retrievable> {
            override val name = "observe"
            override val input = downstream
            override fun toFlow(scope: CoroutineScope) = input.toFlow(scope).onEach { observed.add(it) }
        }

        DefaultSink(tap, "output").toFlow(this).collect()

        assertEquals(values.map { it.id }, observed.filter { it !== TerminalRetrievable }.map { it.id }, "DefaultSink must consume every image, including the final partial batch")
        assertSame(TerminalRetrievable, observed.last())
        assertEquals(count * 4, connection.writes.flatten().size, "Both stages must persist two descriptors per image before completion")
        assertEquals(count * 4, connection.writes.flatten().map { it.id }.toSet().size, "The fix must not persist any descriptor twice")
        observed.filter { it !== TerminalRetrievable }.forEach { assertEquals(4, it.descriptors.size) }
        assertEquals(if (count == 0) 0 else 2, connection.writerRequests)
    }

    @Test
    fun `sink completion waits for the downstream tail writer`() = runBlocking {
        val entered = CountDownLatch(1)
        val release = CountDownLatch(1)
        val connection = RecordingConnection { field ->
            if (field == "downstream") {
                entered.countDown()
                check(release.await(10, TimeUnit.SECONDS)) { "Test did not release writer" }
            }
        }
        val schema = Schema("test", temporary, connection)
        val analyser = ProbeAnalyser()
        val values = List(4) { ingested("image-$it") }
        val context = context(schema, batchSize = 5)
        val upstream = analyser.newExtractor(schema.Field("upstream", analyser), input(*(values + TerminalRetrievable).toTypedArray()), context)
        val downstream = analyser.newExtractor(schema.Field("downstream", analyser), upstream, context)
        val completion = async(Dispatchers.Default) { DefaultSink(downstream, "output").toFlow(this).collect() }
        try {
            assertTrue(entered.await(5, TimeUnit.SECONDS), "The final batch must reach the downstream writer")
            assertFalse(completion.isCompleted, "The pipeline must not complete while persistence is in progress")
            assertEquals(8, connection.writes.flatten().size, "Only the upstream batch has committed at this barrier")
            release.countDown()
            withTimeout(10_000) { completion.await() }
            assertEquals(16, connection.writes.flatten().size)
        } finally {
            release.countDown()
            completion.cancelAndJoin()
        }
    }

    private fun context(schema: Schema, batchSize: Int) = Context(
        schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()),
        local = listOf("probe", "upstream", "downstream").associateWith { mapOf("batchSize" to batchSize.toString()) }
    )

    private fun ingested(text: String) = Ingested(UUID.randomUUID(), "SOURCE:TEXT", listOf(InMemoryTextContent(text)), transient = true)

    private fun input(vararg values: Retrievable) = object : Operator.Nullary<Retrievable> {
        override val name = "input"
        override fun toFlow(scope: CoroutineScope): Flow<Retrievable> = flowOf(*values)
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class ProbeAnalyser : Analyser<TextContent, FloatVectorDescriptor> {
        override val contentClasses = setOf(TextContent::class)
        override val descriptorClass = FloatVectorDescriptor::class
        override fun prototype(field: Schema.Field<*, *>) = FloatVectorDescriptor(vector = Value.FloatVector(floatArrayOf(0f)))
        override fun newExtractor(field: Schema.Field<TextContent, FloatVectorDescriptor>, input: Operator<out Retrievable>, context: Context): Extractor<TextContent, FloatVectorDescriptor> = ProbeExtractor(input, this, field, context)
        override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context): Extractor<TextContent, FloatVectorDescriptor> = ProbeExtractor(input, this, name, context)
        override fun newRetrieverForQuery(field: Schema.Field<TextContent, FloatVectorDescriptor>, query: Query, context: Context): Retriever<TextContent, FloatVectorDescriptor> = throw UnsupportedOperationException()
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class ProbeExtractor : AbstractBatchedExtractor<TextContent, FloatVectorDescriptor> {
        constructor(input: Operator<out Retrievable>, analyser: ProbeAnalyser, field: Schema.Field<TextContent, FloatVectorDescriptor>, context: Context) : super(input, analyser, field, context)
        constructor(input: Operator<out Retrievable>, analyser: ProbeAnalyser, name: String, context: Context) : super(input, analyser, name, context)
        override fun extract(batch: List<Retrievable>): List<List<FloatVectorDescriptor>> = batch.map { value ->
            List(2) { index -> FloatVectorDescriptor(retrievableId = value.id, vector = Value.FloatVector(floatArrayOf(index.toFloat())), field = field) }
        }
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class RecordingConnection(private val beforeWrite: (String) -> Unit = {}) : AbstractConnection("test", BlackholeConnectionProvider()) {
        private val delegate = BlackholeConnection("test", BlackholeConnectionProvider())
        val writes = mutableListOf<List<Descriptor<*>>>()
        var writerRequests = 0
        override fun <T> withTransaction(action: () -> T): T = action()
        override fun getRetrievableInitializer() = delegate.getRetrievableInitializer()
        override fun getRetrievableReader() = delegate.getRetrievableReader()
        override fun getRetrievableWriter() = delegate.getRetrievableWriter()
        override fun description() = "recording test connection"
        override fun close() = delegate.close()
        override fun <D : Descriptor<*>> getDescriptorWriter(field: Schema.Field<*, D>): DescriptorWriter<D> {
            writerRequests++
            return object : DescriptorWriter<D> by delegate.getDescriptorWriter(field) {
                override fun addAll(items: Iterable<D>): Boolean {
                    beforeWrite(field.fieldName)
                    writes.add(items.toList())
                    return true
                }
            }
        }
    }
}
