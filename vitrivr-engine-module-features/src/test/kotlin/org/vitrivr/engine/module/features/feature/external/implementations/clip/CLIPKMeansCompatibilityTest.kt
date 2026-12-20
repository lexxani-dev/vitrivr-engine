package org.vitrivr.engine.module.features.feature.external.implementations.clip

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.types.Value
import java.util.UUID

/**
 * Exercises the team's actual spherical k-means using synthetic vectors, without model assets.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class CLIPKMeansCompatibilityTest {
    @Test
    fun `separated directions stay grouped with stable IDs independent of input order`() {
        val images = listOf(sample(1, 1f, 0f), sample(2, 10f, 0.01f), sample(3, 0f, 1f), sample(4, 0.01f, 10f))
        val forward = CLIPKMeansClusterer.cluster(images, 2)
        val reverse = CLIPKMeansClusterer.cluster(images.reversed(), 2)
        assertEquals(forward, reverse)
        val byId = forward.associateBy { it.retrievableId }
        assertEquals(byId.getValue(id(1)).clusterId, byId.getValue(id(2)).clusterId)
        assertEquals(byId.getValue(id(3)).clusterId, byId.getValue(id(4)).clusterId)
        assertNotEquals(byId.getValue(id(1)).clusterId, byId.getValue(id(3)).clusterId)
        assertEquals(setOf(0, 1), forward.map { it.clusterId }.toSet())
        assertTrue(forward.all { it.cosineDistance.isFinite() && it.cosineDistance in 0.0..2.0 })
    }

    @Test
    fun `identical directions may yield fewer populated clusters without losing images`() {
        val images = listOf(sample(1, 1f, 0f), sample(2, 2f, 0f), sample(3, 3f, 0f))
        val assignments = CLIPKMeansClusterer.cluster(images, 3)
        assertEquals(images.map { it.retrievableId }.toSet(), assignments.map { it.retrievableId }.toSet())
        assertEquals(setOf(0), assignments.map { it.clusterId }.toSet())
        assertTrue(assignments.all { it.cosineDistance == 0.0 })
    }

    @Test
    fun `duplicate images and mixed descriptor dimensionality are rejected`() {
        assertThrows(IllegalArgumentException::class.java) {
            CLIPKMeansClusterer.cluster(listOf(sample(1, 1f, 0f), sample(1, 0f, 1f)), 2)
        }
        assertThrows(IllegalArgumentException::class.java) {
            CLIPKMeansClusterer.cluster(listOf(sample(1, 1f, 0f), sample(2, 1f, 0f, 0f)), 2)
        }
    }

    @Test
    fun `invalid vectors and clustering parameters fail explicitly`() {
        listOf(floatArrayOf(), floatArrayOf(0f, 0f), floatArrayOf(Float.NaN, 1f), floatArrayOf(Float.POSITIVE_INFINITY)).forEach { vector ->
            assertThrows(IllegalArgumentException::class.java) {
                CLIPKMeansClusterer.cluster(listOf(FloatVectorDescriptor(retrievableId = id(1), vector = Value.FloatVector(vector))), 1)
            }
        }
        assertThrows(IllegalArgumentException::class.java) { CLIPKMeansClusterer.cluster(emptyList(), 1) }
        assertThrows(IllegalArgumentException::class.java) { CLIPKMeansClusterer.cluster(listOf(sample(1, 1f, 0f)), 2) }
        assertThrows(IllegalArgumentException::class.java) { CLIPKMeansClusterer.cluster(listOf(sample(1, 1f, 0f)), 1, 0) }
    }

    private fun id(number: Long) = UUID(0, number)
    private fun sample(number: Long, vararg vector: Float) = FloatVectorDescriptor(retrievableId = id(number), vector = Value.FloatVector(vector))
}
