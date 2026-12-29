package org.vitrivr.engine.base.features.external.implementations.iart

import org.vitrivr.engine.base.features.external.api.IartClassificationApi
import org.vitrivr.engine.base.features.external.common.ExternalFesAnalyser
import org.vitrivr.engine.core.context.Context
import org.vitrivr.engine.core.features.AbstractRetriever
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.content.element.TextContent
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.query.Query
import org.vitrivr.engine.core.model.query.bool.SimpleBooleanQuery
import org.vitrivr.engine.core.model.query.fulltext.IartTagTextQuery
import org.vitrivr.engine.core.model.query.fulltext.InvalidIartTagQueryException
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
class IartClassification : ExternalFesAnalyser<ContentElement<*>, IartLabelDescriptor>() {
    /* Text is accepted for retrieval only. Indexing continues to select images. */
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
        field: Schema.Field<ContentElement<*>, IartLabelDescriptor>, input: Operator<out Retrievable>, context: Context
    ) = IartClassificationExtractor(input, field, this, context)

    override fun newRetrieverForQuery(
        field: Schema.Field<ContentElement<*>, IartLabelDescriptor>, query: Query, context: Context
    ): Retriever<ContentElement<*>, IartLabelDescriptor> {
        require(field.analyser == this)
        require(query is SimpleBooleanQuery<*> || query is IartTagTextQuery)
        if (query is IartTagTextQuery) {
            validateClassifier(query.classifier)
        }
        return object : AbstractRetriever<ContentElement<*>, IartLabelDescriptor>(field, query, context) {}
    }

    /** Converts text to a database query without invoking an image or text model. */
    override fun newRetrieverForContent(
        field: Schema.Field<ContentElement<*>, IartLabelDescriptor>,
        content: Map<String, ContentElement<*>>,
        context: Context
    ): Retriever<ContentElement<*>, IartLabelDescriptor> {
        if (content.size != 1 || content.values.singleOrNull() !is TextContent) {
            throw InvalidIartTagQueryException("iART tag search requires exactly one TEXT input.")
        }
        val text = (content.values.single() as TextContent).text.trim { it.isWhitespace() || Character.isSpaceChar(it) || it == '\u0085' }
        val limitText = context[field.fieldName, "limit"]
            ?: field.parameters["tagSearchLimit"]
            ?: IartTagTextQuery.DEFAULT_LIMIT.toString()
        val limit = limitText.toIntOrNull()
            ?: throw InvalidIartTagQueryException("iART tag search limit must be an integer.")
        val classifier = context[field.fieldName, "classifier"]
        validateClassifier(classifier)
        return newRetrieverForQuery(field, IartTagTextQuery(text, classifier, limit), context)
    }

    override fun newRetrieverForDescriptors(
        field: Schema.Field<ContentElement<*>, IartLabelDescriptor>,
        descriptors: Collection<IartLabelDescriptor>,
        context: Context
    ): Retriever<ContentElement<*>, IartLabelDescriptor> {
        /* Validate erased REST collections before reading an element as an iART descriptor. */
        val untyped: Collection<*> = descriptors
        if (untyped.isEmpty() || untyped.any { it !is IartLabelDescriptor }) {
            throw InvalidIartTagQueryException("Expected an iART label descriptor.")
        }
        val label = (untyped.first() as IartLabelDescriptor).label
        return newRetrieverForQuery(field, SimpleBooleanQuery(value = label, attributeName = "label"), context)
    }

    private fun validateClassifier(classifier: String?) {
        if (classifier != null && classifier !in IartClassificationApi.CLASSIFIERS) {
            throw InvalidIartTagQueryException("Unknown original iART classifier '$classifier'.")
        }
    }
}
