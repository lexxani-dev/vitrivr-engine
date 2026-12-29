package org.vitrivr.engine.query.parsing

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.content.element.TextContent
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.query.fulltext.InvalidIartTagQueryException
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.Retrieved
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.operators.retrieve.Retriever
import org.vitrivr.engine.query.model.api.InformationNeedDescription
import org.vitrivr.engine.query.model.api.input.ImageInputData
import org.vitrivr.engine.query.model.api.input.FloatVectorInputData
import org.vitrivr.engine.query.model.api.input.InputData
import org.vitrivr.engine.query.model.api.input.StringInputData
import org.vitrivr.engine.query.model.api.input.TextInputData
import org.vitrivr.engine.query.model.api.operator.OperatorDescription
import java.awt.image.BufferedImage
import java.io.ByteArrayOutputStream
import java.nio.file.Path
import java.util.Base64
import javax.imageio.ImageIO
import java.util.UUID

/**
 * Parser validation and operation-local parameters for native iART tag search.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartTextQueryParserTest {
    @Test
    fun `operation aliases retain their own field parameters without affecting another operation`() {
        val analyser = RecordingAnalyser()
        val schema = schema(analyser)
        val request = InformationNeedDescription(
            inputs = mapOf("text" to TextInputData("abstract")),
            operations = linkedMapOf(
                "first" to OperatorDescription(field = "iarttags", inputs = mapOf("text" to "text"), parameters = mapOf("limit" to "1")),
                "search" to OperatorDescription(field = "iarttags.label", inputs = mapOf("text" to "text"), parameters = mapOf("limit" to "2", "classifier" to "KaggleResnetClassifier"))
            ), output = "search"
        )
        QueryParser(schema).parse(request)
        assertEquals(listOf("1", "2"), analyser.contexts.map { it["iarttags", "limit"] })
        assertNull(analyser.contexts.first()["iarttags", "classifier"])
        assertEquals("KaggleResnetClassifier", analyser.contexts.last()["iarttags", "classifier"])
    }

    @Test
    fun `wrong content is rejected before decoding and before calling the analyser`() {
        val analyser = RecordingAnalyser()
        val schema = schema(analyser)
        for (input in listOf(ImageInputData("not base64"), StringInputData("abstract"))) {
            assertThrows(InvalidIartTagQueryException::class.java) {
                QueryParser(schema).parse(InformationNeedDescription(
                    mapOf("text" to input), mapOf("search" to OperatorDescription(field = "iarttags", inputs = mapOf("text" to "text"))), "search"
                ))
            }
        }
        assertTrue(analyser.contexts.isEmpty())
    }

    @Test
    fun `empty missing multiple inputs and unsupported attributes are rejected`() {
        val analyser = RecordingAnalyser()
        val schema = schema(analyser)
        val bad = listOf(
            OperatorDescription(field = "iarttags", inputs = emptyMap()),
            OperatorDescription(field = "iarttags", inputs = mapOf("text" to "missing")),
            OperatorDescription(field = "iarttags", inputs = mapOf("a" to "text", "b" to "text")),
            OperatorDescription(field = "iarttags.confidence", inputs = mapOf("text" to "text")),
            OperatorDescription(field = "iarttags.label.other", inputs = mapOf("text" to "text"))
        )
        for (operation in bad) {
            assertThrows(InvalidIartTagQueryException::class.java) {
                QueryParser(schema).parse(InformationNeedDescription(mapOf("text" to TextInputData("abstract")), mapOf("search" to operation), "search"))
            }
        }
        assertTrue(analyser.contexts.isEmpty())
    }

    @Test
    fun `non iart complete text follows the existing content route and operation context`() {
        val text = "Une mère et son enfant — a woman holding a child."
        val analyser = parseNonIart(TextInputData(text))
        assertEquals(text, (analyser.content.single() as TextContent).text)
        assertTrue(analyser.descriptors.isEmpty())
    }

    @Test
    fun `non iart image follows the existing content route with original pixels`() {
        val image = BufferedImage(2, 1, BufferedImage.TYPE_INT_RGB)
        image.setRGB(1, 0, 0xff123456.toInt())
        val bytes = ByteArrayOutputStream().also { assertTrue(ImageIO.write(image, "png", it)) }.toByteArray()
        val analyser = parseNonIart(ImageInputData("data:image/png;base64," + Base64.getEncoder().encodeToString(bytes)))
        val actual = analyser.content.single() as ImageContent
        assertEquals(2, actual.width)
        assertEquals(1, actual.height)
        assertEquals(image.getRGB(1, 0), actual.content.getRGB(1, 0))
        assertTrue(analyser.descriptors.isEmpty())
    }

    @Test
    fun `non iart vector follows the existing descriptor route without content conversion`() {
        val vector = listOf(0.125f, -0.5f, 0.75f)
        val analyser = parseNonIart(FloatVectorInputData(vector))
        assertTrue(analyser.content.isEmpty())
        assertArrayEquals(vector.toFloatArray(), (analyser.descriptors.single() as FloatVectorDescriptor).vector.value)
    }

    @Suppress("UNCHECKED_CAST")
    private fun parseNonIart(input: InputData): NonIartRecordingAnalyser {
        val analyser = NonIartRecordingAnalyser()
        val schema = Schema("test", Path.of("."), BlackholeConnection("test", BlackholeConnectionProvider())).apply {
            addField("clip", analyser as Analyser<ContentElement<*>, Descriptor<*>>)
        }
        val parameters = mapOf("limit" to "7", "distance" to "COSINE")
        QueryParser(schema).parse(InformationNeedDescription(
            inputs = mapOf("value" to input),
            operations = mapOf("search" to OperatorDescription(field = "clip", inputs = mapOf("q" to "value"), parameters = parameters)),
            output = "search"
        ))
        val context = analyser.contexts.single()
        assertEquals(parameters, context.local["search"])
        assertFalse(context.local.containsKey("clip"), "Tag-specific operation aliasing must not alter existing analyser contexts")
        return analyser
    }

    /**
     * Records existing content and descriptor routes without running any embedding model.
     *
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class NonIartRecordingAnalyser : Analyser<ContentElement<*>, FloatVectorDescriptor> {
        override val contentClasses = setOf(ContentElement::class)
        override val descriptorClass = FloatVectorDescriptor::class
        val contexts = mutableListOf<Context>()
        val content = mutableListOf<ContentElement<*>>()
        val descriptors = mutableListOf<FloatVectorDescriptor>()
        override fun prototype(field: Schema.Field<*, *>) = FloatVectorDescriptor(vector = Value.FloatVector(floatArrayOf(0f)))
        override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context): Extractor<ContentElement<*>, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newExtractor(field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>, input: Operator<out Retrievable>, context: Context): Extractor<ContentElement<*>, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForQuery(field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>, query: Query, context: Context): Retriever<ContentElement<*>, FloatVectorDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForContent(field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>, content: Map<String, ContentElement<*>>, context: Context): Retriever<ContentElement<*>, FloatVectorDescriptor> {
            this.content.addAll(content.values)
            contexts.add(context)
            return retriever(field)
        }
        override fun newRetrieverForDescriptors(field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>, descriptors: Collection<FloatVectorDescriptor>, context: Context): Retriever<ContentElement<*>, FloatVectorDescriptor> {
            this.descriptors.addAll(descriptors)
            contexts.add(context)
            return retriever(field)
        }
        private fun retriever(field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>) = object : Retriever<ContentElement<*>, FloatVectorDescriptor> {
            override val field = field
            override fun toFlow(scope: CoroutineScope): Flow<Retrieved> = emptyFlow()
        }
    }

    @Suppress("UNCHECKED_CAST")
    private fun schema(analyser: RecordingAnalyser) = Schema("test", Path.of("."), BlackholeConnection("test", BlackholeConnectionProvider())).apply {
        addField("iarttags", analyser as Analyser<ContentElement<*>, Descriptor<*>>)
    }

    /**
     * Captures parsed query contexts without executing retrieval.
     *
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class RecordingAnalyser : Analyser<ContentElement<*>, IartLabelDescriptor> {
        override val contentClasses = setOf(ContentElement::class)
        override val descriptorClass = IartLabelDescriptor::class
        val contexts = mutableListOf<Context>()
        override fun prototype(field: Schema.Field<*, *>) = IartLabelDescriptor(UUID.randomUUID(), null, emptyMap())
        override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context): Extractor<ContentElement<*>, IartLabelDescriptor> = throw UnsupportedOperationException()
        override fun newExtractor(field: Schema.Field<ContentElement<*>, IartLabelDescriptor>, input: Operator<out Retrievable>, context: Context): Extractor<ContentElement<*>, IartLabelDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForQuery(field: Schema.Field<ContentElement<*>, IartLabelDescriptor>, query: Query, context: Context): Retriever<ContentElement<*>, IartLabelDescriptor> = throw UnsupportedOperationException()
        override fun newRetrieverForContent(field: Schema.Field<ContentElement<*>, IartLabelDescriptor>, content: Map<String, ContentElement<*>>, context: Context): Retriever<ContentElement<*>, IartLabelDescriptor> {
            contexts.add(context)
            return object : Retriever<ContentElement<*>, IartLabelDescriptor> {
                override val field = field
                override fun toFlow(scope: CoroutineScope): Flow<Retrieved> = emptyFlow()
            }
        }
    }
}
