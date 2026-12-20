package org.vitrivr.engine.base.features.external.implementations.iart

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.vitrivr.engine.base.features.external.api.IartClassificationApi
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.features.AbstractRetriever
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.content.factory.InMemoryContentFactory
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryImageContent
import org.vitrivr.engine.core.model.content.impl.memory.InMemoryTextContent
import org.vitrivr.engine.core.model.descriptor.scalar.StringDescriptor
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.bool.SimpleBooleanQuery
import org.vitrivr.engine.core.model.query.fulltext.IartTagTextQuery
import org.vitrivr.engine.core.model.query.fulltext.InvalidIartTagQueryException
import org.vitrivr.engine.core.model.types.Value
import java.awt.image.BufferedImage
import java.nio.file.Path

/**
 * No model or PostgreSQL service is involved in constructing a native text query.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartClassificationTextQueryTest {
    private val analyser = IartClassification()
    private val schema = Schema("test", Path.of("."), BlackholeConnection("test", BlackholeConnectionProvider()))
    private val field = schema.Field("iarttags", analyser)

    private fun context(parameters: Map<String, String> = emptyMap()) = Context(
        schema, InMemoryContentFactory().newContentFactory(schema, emptyMap()),
        local = mapOf("iarttags" to parameters)
    )

    private fun query(text: String, parameters: Map<String, String> = emptyMap()): IartTagTextQuery {
        val retriever = analyser.newRetrieverForContent(field, mapOf("text" to InMemoryTextContent(text)), context(parameters))
        return (retriever as AbstractRetriever<*, *>).query as IartTagTextQuery
    }

    @Test
    fun `text search preserves the literal label and applies query options without any model call`() {
        val q = query(" \tPolyphemus %_\\ \n", mapOf("limit" to "3", "classifier" to "IconclassCLIPClassifier"))
        assertEquals("Polyphemus %_\\", q.text)
        assertEquals("IconclassCLIPClassifier", q.classifier)
        assertEquals(3, q.limit)
        assertEquals(100, query("abstract").limit)
        assertNull(query("abstract").classifier)
        assertEquals(setOf(ImageContent::class), analyser.contentClasses, "Retrieval support must not enable text ingestion")
    }

    @Test
    fun `field default can be overridden per query`() {
        val configured = schema.Field("iarttags", analyser, mapOf("tagSearchLimit" to "7"))
        val text = mapOf<String, ContentElement<*>>("text" to InMemoryTextContent("art"))
        val fallback = analyser.newRetrieverForContent(configured, text, context()) as AbstractRetriever<*, *>
        val overridden = analyser.newRetrieverForContent(configured, text, context(mapOf("limit" to "2"))) as AbstractRetriever<*, *>
        assertEquals(7, (fallback.query as IartTagTextQuery).limit)
        assertEquals(2, (overridden.query as IartTagTextQuery).limit)
    }

    @ParameterizedTest
    @ValueSource(strings = ["", " ", "0", "-1", "1001", "3.5", "many", "2147483648"])
    fun `invalid result limits produce a specific input error`(limit: String) {
        assertThrows(InvalidIartTagQueryException::class.java) { query("art", mapOf("limit" to limit)) }
    }

    @ParameterizedTest
    @ValueSource(strings = ["", " ", "unknown", "abstract", "iconclass_clip_classifier", " KaggleResnetClassifier "])
    fun `unknown or blank classifier filters are rejected`(classifier: String) {
        assertThrows(InvalidIartTagQueryException::class.java) { query("art", mapOf("classifier" to classifier)) }
    }

    @Test
    fun `all five canonical classifiers are accepted`() {
        for (classifier in IartClassificationApi.CLASSIFIERS) {
            assertEquals(classifier, query("art", mapOf("classifier" to classifier)).classifier)
        }
    }

    @Test
    fun `wrong empty multiple and blank content inputs are rejected`() {
        val image = InMemoryImageContent(BufferedImage(1, 1, BufferedImage.TYPE_INT_RGB))
        val invalidInputs: List<Map<String, ContentElement<*>>> = listOf(
            emptyMap(), mapOf("image" to image),
            mapOf("a" to InMemoryTextContent("art"), "b" to InMemoryTextContent("paint")),
            mapOf("text" to InMemoryTextContent("\u0085")),
            mapOf("text" to InMemoryTextContent("paint\u0000"))
        )
        for (inputs in invalidInputs) {
            assertThrows(InvalidIartTagQueryException::class.java) {
                analyser.newRetrieverForContent(field, inputs, context())
            }
        }
    }

    @Test
    fun `direct typed queries also reject unknown classifier filters`() {
        assertThrows(InvalidIartTagQueryException::class.java) {
            analyser.newRetrieverForQuery(field, IartTagTextQuery("art", "unknown"), context())
        }
    }

    @Test
    fun `existing exact descriptor lookup retains its original label query`() {
        val descriptor = analyser.prototype(field)
        val retriever = analyser.newRetrieverForDescriptors(field, listOf(descriptor), context()) as AbstractRetriever<*, *>
        val q = retriever.query as SimpleBooleanQuery<*>
        assertEquals(descriptor.label, q.value)
        assertEquals("label", q.attributeName)
    }

    @Test
    @Suppress("UNCHECKED_CAST")
    fun `erased REST descriptor collections fail as input errors rather than cast errors`() {
        val wrong = listOf(StringDescriptor(value = Value.String("art"))) as Collection<IartLabelDescriptor>
        assertThrows(InvalidIartTagQueryException::class.java) {
            analyser.newRetrieverForDescriptors(field, wrong, context())
        }
        assertThrows(InvalidIartTagQueryException::class.java) {
            analyser.newRetrieverForDescriptors(field, emptyList(), context())
        }
    }
}
