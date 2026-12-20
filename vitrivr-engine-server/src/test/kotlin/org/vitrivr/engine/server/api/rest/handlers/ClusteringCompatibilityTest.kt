package org.vitrivr.engine.server.api.rest.handlers

import io.javalin.Javalin
import kotlinx.serialization.json.*
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.vitrivr.engine.core.database.AbstractConnection
import org.vitrivr.engine.core.database.Connection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.database.blackhole.descriptors.BlackholeDescriptorReader
import org.vitrivr.engine.core.database.descriptor.DescriptorReader
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.descriptor.vector.FloatVectorDescriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.core.model.types.Value
import org.vitrivr.engine.module.features.feature.external.implementations.clip.CLIP
import org.vitrivr.engine.server.api.rest.KotlinxJsonMapper
import org.vitrivr.engine.server.api.rest.model.ErrorStatus
import org.vitrivr.engine.server.api.rest.model.ErrorStatusException
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.nio.file.Path
import java.util.UUID

/**
 * Actual team clustering HTTP handler/algorithm with deterministic in-memory descriptors, not a live database.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class ClusteringCompatibilityTest {
    private lateinit var server: Javalin
    private lateinit var connection: MemoryDescriptors
    private lateinit var schema: Schema

    @BeforeEach
    @Suppress("UNCHECKED_CAST")
    fun startServer() {
        connection = MemoryDescriptors()
        schema = Schema("teamtest", Path.of("."), connection)
        schema.addField("clip", CLIP() as Analyser<ContentElement<*>, Descriptor<*>>)
        schema.addField("iartclip", CLIP() as Analyser<ContentElement<*>, Descriptor<*>>)
        connection.values["clip"] = (1L..6L).map { number ->
            FloatVectorDescriptor(retrievableId = UUID(0, number), vector = Value.FloatVector(if (number <= 3) floatArrayOf(1f, 0f) else floatArrayOf(0f, 1f)))
        }
        // This invalid, unrelated iART vector must never be consumed by the team's clip clustering endpoint.
        connection.values["iartclip"] = listOf(FloatVectorDescriptor(retrievableId = UUID(1, 1), vector = Value.FloatVector(floatArrayOf(0f, 0f))))
        server = Javalin.create { it.jsonMapper(KotlinxJsonMapper) }
            .post("/api/teamtest/clusters") { ctx -> executeClustering(ctx, schema) }
            .exception(ErrorStatusException::class.java) { error, ctx -> ctx.status(error.statusCode).json(error.error) }
            .exception(Exception::class.java) { _, ctx -> ctx.status(500).json(ErrorStatus("Internal Server Error")) }
            .start(0)
    }

    @AfterEach
    fun stopServer() { server.stop() }

    @Test
    fun `HTTP clustering returns only team clip IDs while iartclip coexists`() {
        val response = cluster("""{"k":2}""")
        assertEquals(200, response.statusCode())
        val body = Json.parseToJsonElement(response.body()).jsonObject
        assertEquals(2, body.getValue("requestedK").jsonPrimitive.int)
        assertEquals(2, body.getValue("clusterCount").jsonPrimitive.int)
        assertEquals(6, body.getValue("imageCount").jsonPrimitive.int)
        val assignments = body.getValue("assignments").jsonArray
        assertEquals((1L..6L).map { UUID(0, it).toString() }.toSet(), assignments.map { it.jsonObject.getValue("retrievableId").jsonPrimitive.content }.toSet())
        assertEquals(listOf("clip"), connection.fieldsRead.toList())
    }

    @Test
    fun `empty request preserves team default requested cluster count`() {
        val response = cluster("")
        assertEquals(200, response.statusCode())
        val body = Json.parseToJsonElement(response.body()).jsonObject
        assertEquals(6, body.getValue("requestedK").jsonPrimitive.int)
        assertEquals(6, body.getValue("imageCount").jsonPrimitive.int)
    }

    @Test
    fun `malformed JSON and invalid k return client errors`() {
        assertEquals(400, cluster("{").statusCode())
        assertEquals(400, cluster("""{"k":0}""").statusCode())
        assertEquals(400, cluster("""{"k":7}""").statusCode())
    }

    @Test
    fun `an empty team clip collection does not fall back to iartclip`() {
        connection.values["clip"] = emptyList()
        val response = cluster("""{"k":1}""")
        assertEquals(400, response.statusCode())
        assertTrue(response.body().contains("contains no CLIP descriptors"))
        assertEquals(listOf("clip"), connection.fieldsRead.toList())
    }

    private fun cluster(body: String): HttpResponse<String> = HttpClient.newHttpClient().send(
        HttpRequest.newBuilder(URI("http://127.0.0.1:${server.port()}/api/teamtest/clusters"))
            .header("Content-Type", "application/json").POST(HttpRequest.BodyPublishers.ofString(body)).build(),
        HttpResponse.BodyHandlers.ofString()
    )

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class MemoryDescriptors : AbstractConnection("teamtest", BlackholeConnectionProvider()) {
        private val fallback = BlackholeConnection("teamtest", provider)
        val values = mutableMapOf<String, List<FloatVectorDescriptor>>()
        val fieldsRead = mutableListOf<String>()
        override fun <T> withTransaction(action: () -> T) = action()
        override fun getRetrievableInitializer() = fallback.getRetrievableInitializer()
        override fun getRetrievableWriter() = fallback.getRetrievableWriter()
        override fun getRetrievableReader() = fallback.getRetrievableReader()
        override fun description() = "deterministic in-memory descriptor fixture"
        override fun close() = Unit
        @Suppress("UNCHECKED_CAST")
        override fun <D : Descriptor<*>> getDescriptorReader(field: Schema.Field<*, D>): DescriptorReader<D> =
            object : DescriptorReader<D> by BlackholeDescriptorReader(fallback, field) {
                override val connection: Connection get() = this@MemoryDescriptors
                override fun getAll(): Sequence<D> {
                    fieldsRead += field.fieldName
                    return values[field.fieldName].orEmpty().asSequence().map { it as D }
                }
            }
    }
}
