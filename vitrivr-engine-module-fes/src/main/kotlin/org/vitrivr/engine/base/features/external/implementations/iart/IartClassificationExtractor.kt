package org.vitrivr.engine.base.features.external.implementations.iart

import org.vitrivr.engine.base.features.external.api.IartClassificationApi
import org.vitrivr.engine.base.features.external.common.ExternalFesAnalyser
import org.vitrivr.engine.base.features.external.common.FesExtractor
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import java.util.UUID

/**
 * Persists every concept returned by the original iART plugin without extra ranking or truncation.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartClassificationExtractor : FesExtractor<ContentElement<*>, IartLabelDescriptor> {
    constructor(
        input: Operator<out Retrievable>, field: Schema.Field<ContentElement<*>, IartLabelDescriptor>,
        analyser: ExternalFesAnalyser<ContentElement<*>, IartLabelDescriptor>, context: Context
    ) : super(input, field, analyser, context)

    constructor(
        input: Operator<out Retrievable>, name: String,
        analyser: ExternalFesAnalyser<ContentElement<*>, IartLabelDescriptor>, context: Context
    ) : super(input, name, analyser, context)

    private fun parameter(key: String): String? = context[name, key] ?: field?.parameters?.get(key)

    private val api by lazy {
        IartClassificationApi(
            parameter("host") ?: "http://127.0.0.1:5006",
            parameter("timeoutMs")?.toLong() ?: 600000L,
            parameter("retries")?.toInt() ?: 1
        )
    }

    private val classifiers by lazy {
        parameter("classifiers")?.split(',')?.map { it.trim() }?.also { configured ->
            require(configured.isNotEmpty() && configured.distinct().size == configured.size)
            require(configured.all { it in IartClassificationApi.CLASSIFIERS }) { "Unknown original iART classifier" }
        } ?: IartClassificationApi.CLASSIFIERS
    }

    override fun extract(batch: List<Retrievable>): List<List<IartLabelDescriptor>> = batch.map { retrievable ->
        retrievable.content.filterIsInstance<ImageContent>().flatMap { image ->
            classifiers.flatMap { classifier ->
                val result = api.analyse(image, classifier)
                logger.info { "Original iART $classifier returned ${result.concepts.size} concepts for ${retrievable.id}" }
                result.concepts.mapIndexed { position, concept ->
                    IartLabelDescriptor(
                        UUID.randomUUID(), retrievable.id, mapOf(
                            "label" to Value.Text(concept.label), "confidence" to Value.Float(concept.score.toFloat()),
                            "classifier" to Value.String(result.classifier), "plugin" to Value.String(result.plugin),
                            "version" to Value.String(result.version), "concept_type" to Value.String(concept.type),
                            "source_revision" to Value.String(IartClassificationApi.SOURCE_REVISION),
                            "position" to Value.Int(position)
                        ), field
                    )
                }
            }
        }
    }
}
