package org.vitrivr.engine.base.features.external.common

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.model.content.element.TextContent
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.operators.retrieve.Retriever
import java.nio.file.Path

/**
 * Protects team FES fallback behavior while preserving the corrected timeout key.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class FesExtractorConfigurationTest {
    @TempDir lateinit var temporary: Path
    private val fieldSettings = mapOf("host" to "http://field", "model" to "field-model", "timeoutMs" to "111", "pollingIntervalMs" to "222", "retries" to "4")
    private val contextSettings = mapOf("host" to "http://context", "model" to "context-model", "timeoutMs" to "333", "pollingIntervalMs" to "444", "retries" to "5")

    @Test
    fun `operator context overrides schema settings for every FES parameter`() {
        assertEquals(Settings("http://context", "context-model", 333, 444, 5), probe(fieldSettings, contextSettings).settings())
    }

    @Test
    fun `schema settings supply missing operator context`() {
        assertEquals(Settings("http://field", "field-model", 111, 222, 4), probe(fieldSettings).settings())
    }

    @Test
    fun `global context retains precedence over field parameters`() {
        assertEquals(Settings("http://context", "context-model", 333, 444, 5), probe(fieldSettings, global = contextSettings).settings())
    }

    @Test
    fun `invalid context numerics fall back to numeric field values`() {
        val invalid = mapOf("timeoutMs" to "bad", "pollingIntervalMs" to "bad", "retries" to "bad")
        assertEquals(Settings("http://field", "field-model", 111, 222, 4), probe(fieldSettings, invalid).settings())
    }

    @Test
    fun `missing or invalid numeric configuration uses original defaults`() {
        val invalid = mapOf("model" to "configured", "timeoutMs" to "bad", "pollingIntervalMs" to "bad", "retries" to "bad")
        val settings = probe(invalid).settings()
        assertEquals(ExternalFesAnalyser.HOST_PARAMETER_DEFAULT, settings.host)
        assertEquals("configured", settings.model)
        assertEquals(ExternalFesAnalyser.TIMEOUT_MS_PARAMETER_DEFAULT, settings.timeout)
        assertEquals(ExternalFesAnalyser.POLLINGINTERVAL_MS_PARAMETER_DEFAULT, settings.polling)
        assertEquals(ExternalFesAnalyser.RETRIES_PARAMETER_DEFAULT, settings.retries)
    }

    @Test
    fun `named pipeline without schema field uses its operator context`() {
        val schema = schema()
        val context = context(schema, contextSettings)
        val extractor = ProbeAnalyser().newExtractor("probe", input(), context) as ProbeExtractor
        assertEquals(Settings("http://context", "context-model", 333, 444, 5), extractor.settings())
    }

    @Test
    fun `missing model remains an explicit configuration error`() {
        assertThrows(IllegalStateException::class.java) { probe(emptyMap()).settings() }
    }

    private fun probe(fieldSettings: Map<String, String>, local: Map<String, String> = emptyMap(), global: Map<String, String> = emptyMap()): ProbeExtractor {
        val schema = schema()
        val analyser = ProbeAnalyser()
        val field = schema.Field("probe", analyser, fieldSettings)
        return ProbeExtractor(input(), analyser, field, context(schema, local, global))
    }

    private fun schema() = Schema("test", temporary, BlackholeConnection("test", BlackholeConnectionProvider()))
    private fun context(schema: Schema, local: Map<String, String>, global: Map<String, String> = emptyMap()) = Context(
        schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()), local = mapOf("probe" to local), global = global
    )
    private fun input() = object : Operator.Nullary<Retrievable> {
        override val name = "input"
        override fun toFlow(scope: CoroutineScope): Flow<Retrievable> = emptyFlow()
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private data class Settings(val host: String, val model: String, val timeout: Long, val polling: Long, val retries: Int)

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class ProbeAnalyser : ExternalFesAnalyser<TextContent, FloatVectorDescriptor>() {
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
    private class ProbeExtractor : FesExtractor<TextContent, FloatVectorDescriptor> {
        constructor(input: Operator<out Retrievable>, analyser: ProbeAnalyser, field: Schema.Field<TextContent, FloatVectorDescriptor>, context: Context) : super(input, field, analyser, context)
        constructor(input: Operator<out Retrievable>, analyser: ProbeAnalyser, name: String, context: Context) : super(input, name, analyser, context)
        fun settings() = Settings(host, model, timeoutMs, pollingIntervalMs, retries)
        override fun extract(batch: List<Retrievable>): List<List<FloatVectorDescriptor>> = emptyList()
    }
}
