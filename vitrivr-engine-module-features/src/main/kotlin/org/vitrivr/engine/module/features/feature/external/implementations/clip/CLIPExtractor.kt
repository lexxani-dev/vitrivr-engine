package org.vitrivr.engine.module.features.feature.external.implementations.clip

import org.vitrivr.engine.core.features.AbstractExtractor
import org.vitrivr.engine.core.model.content.ContentType
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.content.element.ImageContent
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.retrievable.Retrievable
import org.vitrivr.engine.core.model.retrievable.TerminalRetrievable
import org.vitrivr.engine.core.model.retrievable.attributes.SourceAttribute
import org.vitrivr.engine.core.operators.Operator
import org.vitrivr.engine.core.operators.ingest.Extractor
import org.vitrivr.engine.core.source.MediaType

/**
 * [CLIPExtractor] implementation of an [AbstractExtractor] for [CLIP].
 *
 * @param field Schema field for which the extractor generates descriptors.
 * @param input Operator representing the input data source.
 *
 * @author Rahel Arnold
 * @author Vajihe Ansari
 * @version 1.3.1
 */
class CLIPExtractor : AbstractExtractor<ContentElement<*>, FloatVectorDescriptor> {

    private val host: String
    private val imageInput: CLIP.Companion.ImageInput

    constructor(input: Operator<out Retrievable>, analyser: CLIP, field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>, host: String) : this(input, analyser, field, host, CLIP.Companion.ImageInput.CONTENT)
    constructor(input: Operator<out Retrievable>, analyser: CLIP, name: String, host: String) : this(input, analyser, name, host, CLIP.Companion.ImageInput.CONTENT)

    constructor(input: Operator<out Retrievable>, analyser: CLIP, field: Schema.Field<ContentElement<*>, FloatVectorDescriptor>, host: String, imageInput: CLIP.Companion.ImageInput) : super(input, analyser, field) {
        this.host = host
        this.imageInput = imageInput
    }
    constructor(input: Operator<out Retrievable>, analyser: CLIP, name: String, host: String, imageInput: CLIP.Companion.ImageInput) : super(input, analyser, name) {
        this.host = host
        this.imageInput = imageInput
    }


    /**
     * Internal method to check, if [Retrievable] matches this [Extractor] and should thus be processed.
     *
     * @param retrievable The [Retrievable] to check.
     * @return True on match, false otherwise,
     */
    override fun matches(retrievable: Retrievable): Boolean {
        if (this.imageInput == CLIP.Companion.ImageInput.SOURCE) {
            if (retrievable === TerminalRetrievable) return false
            val source = requireNotNull(retrievable.filteredAttribute(SourceAttribute::class.java)?.source) {
                "CLIP imageInput=source requires an original image SourceAttribute. Use imageInput=content for decoded or transformed content."
            }
            return source.type == MediaType.IMAGE
        }
        val match = retrievable.content.any { it is ImageContent }
        logger.debug {
            "CLIP matches ${retrievable.id}: $match; content=" +
                    retrievable.content.joinToString { it::class.simpleName ?: "unknown" }
        }
        return match
    }
    /**
     * Internal method to perform extraction on [Retrievable].
     **
     * @param retrievable The [Retrievable] to process.
     * @return List of resulting [Descriptor]s.
     */
    override fun extract(retrievable: Retrievable): List<FloatVectorDescriptor> {
        if (this.imageInput == CLIP.Companion.ImageInput.SOURCE) {
            val source = requireNotNull(retrievable.filteredAttribute(SourceAttribute::class.java)?.source) {
                "CLIP imageInput=source requires an original image SourceAttribute."
            }
            return listOf(CLIP.analyseSource(source, this.host).copy(retrievableId = retrievable.id, field = this.field))
        }
        return retrievable.content.filterIsInstance<ImageContent>().map { c ->
            CLIP.analyse(c, this.host).copy(retrievableId = retrievable.id, field = this@CLIPExtractor.field)
        }
    }
}
