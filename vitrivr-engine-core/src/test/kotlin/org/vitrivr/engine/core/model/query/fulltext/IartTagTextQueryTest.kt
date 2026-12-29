package org.vitrivr.engine.core.model.query.fulltext

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.ValueSource

/**
 * Validation of literal native iART label queries.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class IartTagTextQueryTest {
    @Test
    fun `query retains literal text and classifier without changing labels or wildcard syntax`() {
        val text = "50%_\\ O'Brien \u00c9cole"
        val query = IartTagTextQuery(text, "IconclassCLIPClassifier", 7)
        assertEquals(text, query.text)
        assertEquals("IconclassCLIPClassifier", query.classifier)
        assertEquals(7, query.limit)
        assertEquals(100, IartTagTextQuery("abstract").limit)
    }

    @ParameterizedTest
    @ValueSource(strings = ["", " \t\r\n", "\u0085", "\u00a0"])
    fun `blank text is invalid`(text: String) {
        assertThrows(InvalidIartTagQueryException::class.java) { IartTagTextQuery(text) }
    }

    @ParameterizedTest
    @ValueSource(ints = [0, -1, 1001, Int.MAX_VALUE])
    fun `invalid limits are rejected`(limit: Int) {
        assertThrows(InvalidIartTagQueryException::class.java) { IartTagTextQuery("art", limit = limit) }
    }

    @Test
    fun `bounds are inclusive and NUL is not accepted`() {
        assertEquals(1, IartTagTextQuery("art", limit = 1).limit)
        assertEquals(1000, IartTagTextQuery("art", limit = 1000).limit)
        assertEquals(4096, IartTagTextQuery("a".repeat(4096)).text.length)
        assertThrows(InvalidIartTagQueryException::class.java) { IartTagTextQuery("a".repeat(4097)) }
        assertThrows(InvalidIartTagQueryException::class.java) { IartTagTextQuery("art\u0000") }
        assertThrows(InvalidIartTagQueryException::class.java) { IartTagTextQuery("art", "classifier\u0000") }
    }

    @ParameterizedTest
    @ValueSource(strings = ["", " \t", "\u0085"])
    fun `provided blank classifier is not an omitted filter`(classifier: String) {
        assertThrows(InvalidIartTagQueryException::class.java) { IartTagTextQuery("art", classifier) }
    }
}
