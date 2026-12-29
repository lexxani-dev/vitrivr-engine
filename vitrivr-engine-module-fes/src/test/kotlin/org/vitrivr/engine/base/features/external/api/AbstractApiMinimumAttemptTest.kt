package org.vitrivr.engine.base.features.external.api

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource
import org.openapitools.client.models.JobState
import org.openapitools.client.models.JobStatus
import org.vitrivr.engine.base.features.external.api.model.JobResult

/**
 * Exercises actual analysis loops without an external service or model.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class AbstractApiMinimumAttemptTest {
    @ParameterizedTest
    @ValueSource(ints = [0, -3])
    fun `single analysis executes at least once for zero or negative retries`(retries: Int) {
        val api = ProbeApi(retries)
        assertEquals("single-result", api.analyse("input"))
        assertEquals(1, api.singleStarts)
        assertEquals(1, api.singlePolls)
        assertEquals("input", api.singleInput)
    }

    @ParameterizedTest
    @ValueSource(ints = [0, -3])
    fun `batched analysis executes at least once for zero or negative retries`(retries: Int) {
        val api = ProbeApi(retries)
        assertEquals(listOf("first-result", "second-result"), api.analyseBatched(listOf("first", "second")))
        assertEquals(1, api.batchStarts)
        assertEquals(1, api.batchPolls)
        assertEquals(listOf("first", "second"), api.batchInput)
    }

    @ParameterizedTest
    @ValueSource(ints = [-1, 0, 3])
    fun `failed jobs stop at the original positive attempt bound`(retries: Int) {
        val single = ProbeApi(retries, fail = true)
        assertNull(single.analyse("input"))
        assertEquals(retries.coerceAtLeast(1), single.singleStarts)
        assertEquals(0, single.singlePolls)
        val batch = ProbeApi(retries, fail = true)
        assertThrows(IllegalStateException::class.java) { batch.analyseBatched(listOf("input")) }
        assertEquals(retries.coerceAtLeast(1), batch.batchStarts)
        assertEquals(0, batch.batchPolls)
    }

    /**
     * @author Vajihe Ansari
     * @version 1.0.0
     */
    private class ProbeApi(retries: Int, private val fail: Boolean = false) : AbstractApi<String, String>(
        "http://unused.invalid", "probe", 1000, 0, retries
    ) {
        var singleStarts = 0
        var batchStarts = 0
        var singlePolls = 0
        var batchPolls = 0
        var singleInput: String? = null
        var batchInput: List<String>? = null
        override suspend fun startJob(input: String): JobStatus {
            singleStarts++
            singleInput = input
            return JobStatus("single", if (fail) JobState.failed else JobState.complete)
        }
        override suspend fun startBatchedJob(input: List<String>): JobStatus {
            batchStarts++
            batchInput = input
            return JobStatus("batch", if (fail) JobState.failed else JobState.complete)
        }
        override suspend fun pollJob(jobId: String): JobResult<String> {
            singlePolls++
            return JobResult(JobState.complete, "single-result")
        }
        override suspend fun pollBatchedJob(jobId: String): JobResult<List<String>> {
            batchPolls++
            return JobResult(JobState.complete, listOf("first-result", "second-result"))
        }
    }
}
