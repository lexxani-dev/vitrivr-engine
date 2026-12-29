package org.vitrivr.engine.query.model.api.result

import kotlinx.serialization.Serializable
import org.vitrivr.engine.core.model.descriptor.struct.IartLabelDescriptor
import org.vitrivr.engine.core.model.types.DescriptorMapContentOnlySerializer
import org.vitrivr.engine.core.model.types.Value

/**
 * One unchanged persisted tag, retained separately when several labels match the same image.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
@Serializable
data class IartTagMatch(
    val id: String,
    val field: String?,
    @Serializable(with = DescriptorMapContentOnlySerializer::class)
    val values: Map<String, Value<*>>
) {
    constructor(descriptor: IartLabelDescriptor) : this(
        descriptor.id.toString(),
        descriptor.field?.fieldName,
        descriptor.values().mapValues { requireNotNull(it.value) }
    )
}
