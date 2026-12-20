package org.vitrivr.engine.base.features.external.implementations.iart

import org.vitrivr.engine.base.features.external.common.ExternalFesAnalyser
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.features.AbstractRetriever
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.query.bool.SimpleBooleanQuery
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.retrieve.Retriever
import java.util.UUID

/**
 * Original iART classifiers with their own thresholds, label space and provenance.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartClassification : ExternalFesAnalyser<ImageContent, IartLabelDescriptor>() {
    override val contentClasses = setOf(ImageContent::class)
    override val descriptorClass = IartLabelDescriptor::class

    override fun prototype(field: Schema.Field<*, *>): IartLabelDescriptor = IartLabelDescriptor(
        UUID.randomUUID(), UUID.randomUUID(), mapOf(
            "label" to Value.Text(""), "confidence" to Value.Float(0f),
            "classifier" to Value.String(""), "plugin" to Value.String(""),
            "version" to Value.String(""), "concept_type" to Value.String(""),
            "source_revision" to Value.String(""), "position" to Value.Int(0)
        )
    )

    override fun newExtractor(name: String, input: Operator<out Retrievable>, context: Context) =
        IartClassificationExtractor(input, name, this, context)

    override fun newExtractor(
        field: Schema.Field<ImageContent, IartLabelDescriptor>, input: Operator<out Retrievable>, context: Context
    ) = IartClassificationExtractor(input, field, this, context)

    override fun newRetrieverForQuery(
        field: Schema.Field<ImageContent, IartLabelDescriptor>, query: Query, context: Context
    ): Retriever<ImageContent, IartLabelDescriptor> {
        require(field.analyser == this)
        require(query is SimpleBooleanQuery<*>)
        return object : AbstractRetriever<ImageContent, IartLabelDescriptor>(field, query, context) {}
    }

    override fun newRetrieverForDescriptors(
        field: Schema.Field<ImageContent, IartLabelDescriptor>, descriptors: Collection<IartLabelDescriptor>, context: Context
    ): Retriever<ImageContent, IartLabelDescriptor> {
        val label = descriptors.firstOrNull()?.label ?: throw IllegalArgumentException("No iART label provided")
        return newRetrieverForQuery(field, SimpleBooleanQuery(value = label, attributeName = "label"), context)
    }
}
