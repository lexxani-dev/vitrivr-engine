package org.vitrivr.engine.core.model.descriptor.struct

import org.vitrivr.engine.core.model.descriptor.Attribute
import org.vitrivr.engine.core.model.descriptor.AttributeName
import org.vitrivr.engine.core.model.descriptor.DescriptorId
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.retrievable.RetrievableId
import org.vitrivr.engine.core.model.types.Type
import org.vitrivr.engine.core.model.types.Value

/**
 * An original iART concept, its score, category, and classifier provenance.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartLabelDescriptor(
    override val id: DescriptorId,
    override val retrievableId: RetrievableId?,
    values: Map<AttributeName, Value<*>?>,
    override val field: Schema.Field<*, IartLabelDescriptor>? = null
) : StructDescriptor<IartLabelDescriptor>(id, retrievableId, LAYOUT, values, field) {
    companion object {
        val LAYOUT = listOf(
            Attribute("label", Type.Text),
            Attribute("confidence", Type.Float),
            Attribute("classifier", Type.String),
            Attribute("plugin", Type.String),
            Attribute("version", Type.String),
            Attribute("concept_type", Type.String),
            Attribute("source_revision", Type.String),
            Attribute("position", Type.Int)
        )
    }

    val label: Value.Text by this.values
    val confidence: Value.Float by this.values

    override fun copy(id: DescriptorId, retrievableId: RetrievableId?, field: Schema.Field<*, IartLabelDescriptor>?) =
        IartLabelDescriptor(id, retrievableId, HashMap(this.values), field)
}
