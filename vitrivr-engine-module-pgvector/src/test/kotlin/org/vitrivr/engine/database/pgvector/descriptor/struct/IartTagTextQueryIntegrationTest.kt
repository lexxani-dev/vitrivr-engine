package org.vitrivr.engine.database.pgvector.descriptor.struct

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.AfterAll
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Assumptions.assumeTrue
import org.junit.jupiter.api.BeforeAll
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.TestInstance
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.descriptor.DescriptorReader
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.descriptor.struct.LabelDescriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.query.basics.ComparisonOperator
import org.vitrivr.engine.core.model.query.bool.SimpleBooleanQuery
import org.vitrivr.engine.core.model.query.fulltext.IartTagTextQuery
import org.vitrivr.engine.core.model.retrievable.Ingested
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.Retrieved
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.operators.retrieve.Retriever
import org.vitrivr.engine.database.pgvector.PgVectorConnection
import org.vitrivr.engine.database.pgvector.PgVectorConnectionProvider
import org.vitrivr.engine.database.pgvector.tables.StructDescriptorTable
import java.nio.file.Files
import java.nio.file.Paths
import java.sql.DriverManager
import java.util.UUID

/**
 * Real PostgreSQL query tests, never run against an existing application schema.
 * Set IART_TAG_PG_CONFIG to a local schema JSON whose connection parameters can
 * reach PostgreSQL. Only a fresh UUID-named schema is created and cleaned up.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class IartTagTextQueryIntegrationTest {
    private val ownedSchema = "iart_tag_test_" + UUID.randomUUID().toString().replace("-", "")
    private var ownsSchema = false
    private lateinit var connection: PgVectorConnection
    private lateinit var schema: Schema
    private lateinit var field: Schema.Field<ImageContent, IartLabelDescriptor>
    private lateinit var reader: DescriptorReader<IartLabelDescriptor>
    private lateinit var parameters: Map<String, String>
    private lateinit var jdbcUrl: String
    private lateinit var descriptors: List<IartLabelDescriptor>

    private val first = UUID.fromString("00000000-0000-0000-0000-000000000001")
    private val second = UUID.fromString("00000000-0000-0000-0000-000000000002")
    private val third = UUID.fromString("80000000-0000-0000-0000-000000000003")
    private val metadataOnly = UUID.fromString("ffffffff-ffff-ffff-ffff-ffffffffffff")

    @BeforeAll
    fun prepareOwnedSchema() {
        val config = System.getenv("IART_TAG_PG_CONFIG")
        assumeTrue(!config.isNullOrBlank(), "Set IART_TAG_PG_CONFIG for real PostgreSQL integration tests")
        val document = Json.parseToJsonElement(Files.readString(Paths.get(config!!)).removePrefix("\uFEFF")).jsonObject
        val definition = document["schemas"]?.jsonObject?.values?.first()?.jsonObject ?: document
        parameters = definition.getValue("connection").jsonObject.getValue("parameters").jsonObject
            .mapValues { it.value.jsonPrimitive.content }
        jdbcUrl = "jdbc:postgresql://${parameters["host"] ?: "127.0.0.1"}:${parameters["port"] ?: "5432"}/${parameters["database"] ?: "postgres"}"
        DriverManager.getConnection(jdbcUrl, parameters["username"] ?: "postgres", parameters["password"] ?: "postgres").use { jdbc ->
            jdbc.prepareStatement("SELECT EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = ?)").use { statement ->
                statement.setString(1, ownedSchema)
                statement.executeQuery().use { rows -> rows.next(); check(!rows.getBoolean(1)) { "Refusing to initialize an existing schema" } }
            }
        }
        val provider = PgVectorConnectionProvider().also { it.initialize() }
        connection = provider.openConnection(ownedSchema, parameters) as PgVectorConnection
        ownsSchema = true
        schema = Schema(ownedSchema, Paths.get("."), connection)
        field = schema.Field("iarttags", object : NoExtractionAnalyser<IartLabelDescriptor>() {
            override val descriptorClass = IartLabelDescriptor::class
            override fun prototype(field: Schema.Field<*, *>) = tag(first, "", ICON, 0)
        })
        connection.getRetrievableInitializer().initialize()
        connection.getDescriptorInitializer(field).initialize()
        val images = listOf(first, second, third, metadataOnly).map { id ->
            Ingested(id, if (id == metadataOnly) "abstract_metadata_only" else "SOURCE:TEST", emptyList(), emptySet(), emptySet(), emptySet(), true)
        }
        assertTrue(connection.getRetrievableWriter().addAll(images))
        descriptors = listOf(
            tag(first, "Abstract painting", ICON, 0),
            tag(first, "abstract idea; Justice", ICON, 1),
            tag(first, "100% Pure_Art\\Study", KAGGLE, 0),
            tag(first, "A portrait by O'Keeffe", KAGGLE, 1),
            tag(second, "ABSTRACT portrait", KAGGLE, 0),
            tag(second, "ordinary tree", ICON, 0),
            tag(second, "ScUlPtUrE and ÉCOLE", ICON, 1),
            tag(third, "Abstract geometry", ICON, 0),
            tag(metadataOnly, "ordinary object", ICON, 0, "abstract_plugin_metadata")
        )
        assertTrue(connection.getDescriptorWriter(field).addAll(descriptors))
        reader = connection.getDescriptorReader(field)
    }

    @AfterAll
    fun cleanupOnlyOwnedSchema() {
        if (!ownsSchema) return
        check(ownedSchema.matches(Regex("^iart_tag_test_[a-f0-9]{32}$"))) { "Refusing unsafe cleanup target" }
        // This random schema was explicitly checked absent before this test created it.
        DriverManager.getConnection(jdbcUrl, parameters["username"] ?: "postgres", parameters["password"] ?: "postgres").use { jdbc ->
            jdbc.createStatement().use { it.execute("DROP SCHEMA \"$ownedSchema\" CASCADE") }
        }
        connection.jdbc.close()
        connection.close()
    }

    @Test
    fun caseInsensitivePartialAndUnicodeLabels() {
        assertEquals(listOf(first, second, third), ids("aBsTrAc"))
        assertEquals(listOf(second), ids("sculpt"))
        assertEquals(listOf(second), ids("école"))
    }

    @Test
    fun classifierMustMatchTheSameLabelRow() {
        // First has abstract Iconclass tags and non-abstract Kaggle tags. It must not leak into this result.
        assertEquals(listOf(second), ids("abstract", KAGGLE))
        assertEquals(listOf(first, third), ids("abstract", ICON))
        assertEquals(emptyList<UUID>(), ids("abstract", "ImageNetResnetClassifier"))
    }

    @Test
    fun distinctImageLimitDoesNotTruncateMatchingTags() {
        val one = search("abstract", limit = 1)
        assertEquals(listOf(first), one.map { it.id })
        assertEquals(2, one.single().descriptors.filterIsInstance<IartLabelDescriptor>().size)
        assertEquals(listOf(first, second), ids("abstract", limit = 2))
        assertEquals(3, ids("abstract", limit = 1000).size)
        assertEquals(2, reader.query(IartTagTextQuery("abstract", limit = 1)).count())
    }

    @Test
    fun deterministicPostgresUuidOrderIsRepeated() {
        repeat(3) { assertEquals(listOf(first, second, third), ids("abstract")) }
        // Java UUID's signed comparison would put third first; SQL UUID ordering must be retained.
        assertEquals(listOf(first, second, third), ids("abstract").sortedBy { it.toString() })
    }

    @Test
    fun percentUnderscoreAndBackslashAreLiteral() {
        for (text in listOf("%", "_Art", "\\")) {
            val result = search(text)
            assertEquals(listOf(first), result.map { it.id })
            assertEquals("100% Pure_Art\\Study", result.single().descriptors.filterIsInstance<IartLabelDescriptor>().single().label.value)
        }
        assertTrue(search("_not_any_character_").isEmpty())
    }

    @Test
    fun apostrophesAreParametersNotSql() {
        assertEquals(listOf(first), ids("O'Keeffe"))
        assertTrue(search("' OR 1=1 --").isEmpty())
        assertTrue(search("does-not-exist").isEmpty())
        assertEquals(descriptors.size.toLong(), reader.count())
    }

    @Test
    fun onlyLabelsAreSearched() {
        val ids = ids("abstract")
        assertFalse(metadataOnly in ids)
        assertTrue(search("abstract_plugin_metadata").isEmpty())
        assertTrue(search("SOURCE:TEST").isEmpty())
    }

    @Test
    fun matchingDescriptorValuesAndProvenanceArePreserved() {
        val result = search("abstract", ICON, 1).single()
        val actual = result.descriptors.filterIsInstance<IartLabelDescriptor>()
        val expected = descriptors.filter { it.retrievableId == first && it.label.value.contains("abstract", ignoreCase = true) }
        assertEquals(expected.map { it.id }, actual.map { it.id })
        for ((left, right) in expected.zip(actual)) {
            assertEquals(left.values().mapValues { it.value?.value }, right.values().mapValues { it.value?.value })
            assertEquals(left.confidence.value.toRawBits(), right.confidence.value.toRawBits())
            assertEquals(left.retrievableId, right.retrievableId)
        }
    }

    @Test
    fun existingBooleanExactLabelQueriesRemainUnchanged() {
        val query = SimpleBooleanQuery(Value.Text("Abstract painting"), ComparisonOperator.EQ, "label")
        val rows = reader.queryAndJoin(query).toList()
        assertEquals(listOf(first), rows.map { it.id })
        val actual = rows.single().descriptors.filterIsInstance<IartLabelDescriptor>().single()
        val expected = descriptors.single { it.label.value == "Abstract painting" }
        assertEquals(expected.id, actual.id)
        assertEquals(expected.values().mapValues { it.value?.value }, actual.values().mapValues { it.value?.value })
        assertTrue(reader.query(SimpleBooleanQuery(Value.Text("abstract painting"), ComparisonOperator.EQ, "label")).none(),
            "Existing Boolean EQ retains exact, case-sensitive equality")
        assertTrue(reader.query(SimpleBooleanQuery(Value.Text("not-present"), ComparisonOperator.EQ, "label")).none())
    }

    @Test
    fun tagQueryCannotBeUsedAgainstAnotherStructType() {
        val other = schema.Field("genericlabels", object : NoExtractionAnalyser<LabelDescriptor>() {
            override val descriptorClass = LabelDescriptor::class
            override fun prototype(field: Schema.Field<*, *>) = LabelDescriptor(UUID.randomUUID(), null, "example")
        })
        assertThrows(IllegalArgumentException::class.java) { StructDescriptorTable(other).parse(IartTagTextQuery("example")) }
    }

    private fun search(text: String, classifier: String? = null, limit: Int = 100): List<Retrieved> =
        reader.queryAndJoin(IartTagTextQuery(text, classifier, limit)).toList()

    private fun ids(text: String, classifier: String? = null, limit: Int = 100) = search(text, classifier, limit).map { it.id }

    private fun tag(image: UUID, label: String, classifier: String, position: Int, plugin: String = "original_plugin") = IartLabelDescriptor(
        UUID.randomUUID(), image, mapOf(
            "label" to Value.Text(label), "confidence" to Value.Float(0.713579f),
            "classifier" to Value.String(classifier), "plugin" to Value.String(plugin),
            "version" to Value.String("0.1"), "concept_type" to Value.String("concept"),
            "source_revision" to Value.String("4e918250230594c7c09f26ab96cd664b7a392870"),
            "position" to Value.Int(position)
        )
    )

    /**
     * Database-only analyser fixture; extraction is deliberately unavailable.
     *
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private abstract class NoExtractionAnalyser<D : Descriptor<*>> : Analyser<ImageContent, D> {
        override val contentClasses = setOf(ImageContent::class)
        override fun newExtractor(field: Schema.Field<ImageContent, D>, input: Operator<out Retrievable>, context: Context): Extractor<ImageContent, D> =
            throw UnsupportedOperationException("Database-only test analyser")
        override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context): Extractor<ImageContent, D> =
            throw UnsupportedOperationException("Database-only test analyser")
        override fun newRetrieverForQuery(field: Schema.Field<ImageContent, D>, query: Query, context: Context): Retriever<ImageContent, D> =
            throw UnsupportedOperationException("Database-only test analyser")
    }

    companion object {
        private const val ICON = "IconclassCLIPClassifier"
        private const val KAGGLE = "KaggleResnetClassifier"
    }
}
