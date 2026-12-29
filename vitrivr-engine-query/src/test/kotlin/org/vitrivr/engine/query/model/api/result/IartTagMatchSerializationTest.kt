package org.vitrivr.engine.query.model.api.result

import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.*
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.vitrivr.engine.core.model.descriptor.scalar.TextDescriptor
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.retrievable.Retrieved
import org.vitrivr.engine.core.model.types.Value
import java.util.UUID

/**
 * Serialization coverage for persisted iART matches and the legacy response contract.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartTagMatchSerializationTest {
    private val json = Json { encodeDefaults = true }

    @Test
    fun `all matching original tags survive serialization without confidence reranking`() {
        val image = UUID(0, 1)
        val first = tag(image, "abstract art", 0.25f, 0)
        val second = tag(image, "abstract painting", 0.875f, 1)
        val result = QueryResult(listOf(Retrieved(image, "SOURCE:IMAGE", descriptors = linkedSetOf(second, first))))
        val output = json.parseToJsonElement(json.encodeToString(result)).jsonObject["retrievables"]!!.jsonArray.single().jsonObject
        assertEquals(0.0, output["score"]!!.jsonPrimitive.double, "Classifier confidence is not a search-relevance score")
        assertTrue(output.containsKey("descriptors"), "Legacy flat descriptor response remains available")
        val tags = output["tagMatches"]!!.jsonArray
        assertEquals(2, tags.size)
        for ((index, expected) in listOf(first, second).withIndex()) {
            val entry = tags[index].jsonObject
            assertEquals(expected.id.toString(), entry["id"]!!.jsonPrimitive.content)
            val values = entry["values"]!!.jsonObject
            assertEquals(expected.label.value, values["label"]!!.jsonPrimitive.content)
            assertEquals(expected.confidence.value, values["confidence"]!!.jsonPrimitive.float)
            assertEquals("IconclassCLIPClassifier", values["classifier"]!!.jsonPrimitive.content)
            assertEquals("iconclass_clip_classifier", values["plugin"]!!.jsonPrimitive.content)
            assertEquals("0.1", values["version"]!!.jsonPrimitive.content)
            assertEquals("concept", values["concept_type"]!!.jsonPrimitive.content)
            assertEquals("original-revision", values["source_revision"]!!.jsonPrimitive.content)
            assertEquals(index, values["position"]!!.jsonPrimitive.int)
        }
    }

    @Test
    fun `mixed classifier tags have deterministic classifier and original position order`() {
        val image = UUID(0, 3)
        val iconFirst = tag(image, "abstract idea", 0.9f, 0)
        val iconLast = tag(image, "abstract artwork", 0.2f, 1)
        val imetFirst = tag(image, "abstract", 0.1f, 0, "IMet2020ResnetClassifier")
        val imetLast = tag(image, "abstract art", 0.8f, 2, "IMet2020ResnetClassifier")
        val shuffled = linkedSetOf(iconLast, imetLast, iconFirst, imetFirst)
        val result = QueryResult(listOf(Retrieved(image, "SOURCE:IMAGE", descriptors = shuffled)))
        val tags = json.parseToJsonElement(json.encodeToString(result)).jsonObject["retrievables"]!!.jsonArray
            .single().jsonObject["tagMatches"]!!.jsonArray
        val expected = listOf(imetFirst, imetLast, iconFirst, iconLast)
        assertEquals(expected.map { it.id.toString() }, tags.map { it.jsonObject["id"]!!.jsonPrimitive.content })
        assertEquals(expected.map { it.confidence.value }, tags.map { it.jsonObject["values"]!!.jsonObject["confidence"]!!.jsonPrimitive.float })
        assertEquals(listOf(0, 2, 0, 1), tags.map { it.jsonObject["values"]!!.jsonObject["position"]!!.jsonPrimitive.int })
        assertEquals(listOf("IMet2020ResnetClassifier", "IMet2020ResnetClassifier", "IconclassCLIPClassifier", "IconclassCLIPClassifier"),
            tags.map { it.jsonObject["values"]!!.jsonObject["classifier"]!!.jsonPrimitive.content })
    }

    @Test
    fun `non iart results omit the additive field even when defaults are encoded`() {
        val image = Retrieved(UUID(0, 2), "SOURCE:IMAGE", descriptors = setOf(TextDescriptor(id = UUID(0, 20), retrievableId = UUID(0, 2), value = Value.Text("existing text"))))
        val output = json.parseToJsonElement(json.encodeToString(QueryResult(listOf(image)))).jsonObject["retrievables"]!!.jsonArray.single().jsonObject
        assertFalse(output.containsKey("tagMatches"))
    }

    private fun tag(image: UUID, label: String, confidence: Float, position: Int, classifier: String = "IconclassCLIPClassifier") = IartLabelDescriptor(
        UUID(0, (10 + position + if (classifier == "IconclassCLIPClassifier") 0 else 100).toLong()), image, mapOf(
            "label" to Value.Text(label), "confidence" to Value.Float(confidence),
            "classifier" to Value.String(classifier), "plugin" to Value.String("iconclass_clip_classifier"),
            "version" to Value.String("0.1"), "concept_type" to Value.String("concept"),
            "source_revision" to Value.String("original-revision"), "position" to Value.Int(position)
        )
    )
}
