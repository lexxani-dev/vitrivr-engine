package org.vitrivr.engine.server.api.rest.handlers

import io.javalin.Javalin
import kotlinx.serialization.json.JsonPrimitive
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.vitrivr.engine.core.config.pipeline.execution.ExecutionServer
import org.vitrivr.engine.core.database.blackhole.BlackholeConnection
import org.vitrivr.engine.core.database.blackhole.BlackholeConnectionProvider
import org.vitrivr.engine.core.model.content.element.ContentElement
import org.vitrivr.engine.core.model.descriptor.Descriptor
import org.vitrivr.engine.core.model.metamodel.Analyser
import org.vitrivr.engine.core.model.metamodel.Schema
import org.vitrivr.engine.module.features.feature.external.implementations.clip.CLIP
import org.vitrivr.engine.server.api.rest.KotlinxJsonMapper
import org.vitrivr.engine.server.api.rest.model.ErrorStatus
import org.vitrivr.engine.server.api.rest.model.ErrorStatusException
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.nio.file.Path

/**
 * Exercises the real query handler and its existing error-status mapping over HTTP.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class CLIPQueryValidationTest {
    private lateinit var server: Javalin

    @BeforeEach
    @Suppress("UNCHECKED_CAST")
    fun startServer() {
        val schema = Schema("test", Path.of("."), BlackholeConnection("test", BlackholeConnectionProvider()))
        schema.addField("iartclip", CLIP() as Analyser<ContentElement<*>, Descriptor<*>>, mapOf("host" to "http://127.0.0.1:1"))
        val executor = ExecutionServer()
        server = Javalin.create { it.jsonMapper(KotlinxJsonMapper) }
            .post("/api/test/query") { ctx -> executeQuery(ctx, schema, executor) }
            .exception(ErrorStatusException::class.java) { error, ctx -> ctx.status(error.statusCode).json(error.error) }
            .exception(Exception::class.java) { _, ctx -> ctx.status(500).json(ErrorStatus("Internal Server Error")) }
            .start(0)
    }

    @AfterEach
    fun stopServer() { server.stop() }

    @ParameterizedTest
    @ValueSource(strings = ["", " \t\r\n", "\u0085"])
    fun `blank CLIP request returns bad request rather than internal server error`(text: String) {
        val response = query(text)
        assertEquals(400, response.statusCode())
        assertTrue(response.body().contains("CLIP text input must not be blank."))
    }

    @Test
    fun `unrelated parser exceptions retain their existing mapping`() {
        val response = query("a man behind a white piano", "missingfield")
        assertEquals(500, response.statusCode())
    }

    private fun query(text: String, field: String = "iartclip"): HttpResponse<String> {
        val body = """{"inputs":{"txt":{"type":"TEXT","data":${JsonPrimitive(text)}}},"operations":{"iartclip":{"field":"$field","inputs":{"txt":"txt"}}},"output":"iartclip"}"""
        val request = HttpRequest.newBuilder(URI("http://127.0.0.1:${server.port()}/api/test/query"))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body)).build()
        return HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString())
    }
}
