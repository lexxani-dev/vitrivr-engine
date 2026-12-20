package org.vitrivr.engine.base.features.external.api

import kotlinx.serialization.json.*
import org.vitrivr.engine.core.model.content.element.ImageContent
import java.io.IOException
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.time.Duration

/**
 * Client for the local bridge that executes the pinned original iART plugins.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartClassificationApi(host: String, timeoutMs: Long, private val attempts: Int) {
    companion object {
        const val SOURCE_REVISION = "4e918250230594c7c09f26ab96cd664b7a392870"
        val CLASSIFIERS = listOf(
            "IconclassCLIPClassifier", "IconclassLSTMClassifier", "KaggleResnetClassifier",
            "IMet2020ResnetClassifier", "ImageNetResnetClassifier"
        )
    }

    private val timeout = Duration.ofMillis(timeoutMs)
    private val client = HttpClient.newBuilder().connectTimeout(timeout).build()
    private val endpoint = URI.create(host.trimEnd('/') + "/classify")

    fun analyse(image: ImageContent, classifier: String): IartResult {
        require(classifier in CLASSIFIERS) { "Unsupported original iART classifier: $classifier" }
        val body = buildJsonObject {
            put("classifier", classifier)
            put("image", image.toDataUrl())
        }
        val request = HttpRequest.newBuilder(endpoint).timeout(timeout)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body.toString())).build()
        var failure: IOException? = null
        repeat(attempts.coerceAtLeast(1)) {
            val response = try {
                client.send(request, HttpResponse.BodyHandlers.ofString())
            } catch (e: InterruptedException) {
                Thread.currentThread().interrupt()
                throw e
            } catch (e: IOException) {
                failure = e
                return@repeat
            }
            if (response.statusCode() >= 500) {
                failure = IOException("iART bridge HTTP ${response.statusCode()}: ${response.body().take(1000)}")
                return@repeat
            }
            check(response.statusCode() == 200) { "iART bridge HTTP ${response.statusCode()}: ${response.body().take(1000)}" }
            val result = Json.parseToJsonElement(response.body()).jsonObject
            check(result.getValue("classifier").jsonPrimitive.content == classifier) { "iART classifier mismatch" }
            check(result.getValue("indexer_revision").jsonPrimitive.content == SOURCE_REVISION) { "iART revision mismatch" }
            val concepts = result.getValue("concepts").jsonArray.map { element ->
                val concept = element.jsonObject
                val score = concept.getValue("score").jsonPrimitive.double
                check(score.isFinite() && score >= 0) { "Invalid iART score" }
                IartConcept(concept.getValue("label").jsonPrimitive.content, concept.getValue("type").jsonPrimitive.content, score)
            }
            return IartResult(
                classifier, result.getValue("plugin").jsonPrimitive.content,
                result.getValue("version").jsonPrimitive.content, concepts
            )
        }
        throw IOException("Original iART classification failed for $classifier", failure)
    }
}

/**
 * @author Vajihe Ansari
 * @version 1.0.0
 */
data class IartConcept(val label: String, val type: String, val score: Double)
/**
 * @author Vajihe Ansari
 * @version 1.0.0
 */
data class IartResult(val classifier: String, val plugin: String, val version: String, val concepts: List<IartConcept>)
