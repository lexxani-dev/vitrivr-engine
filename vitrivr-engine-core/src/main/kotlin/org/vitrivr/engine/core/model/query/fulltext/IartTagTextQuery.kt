package org.vitrivr.engine.core.model.query.fulltext

import org.vitrivr.engine.core.model.query.Query

/**
 * A literal, case-insensitive substring search over persisted iART labels.
 *
 * [limit] counts distinct images, rather than matching tag rows. Label confidence
 * is stored model output and is not interpreted as a text-search relevance score.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
data class IartTagTextQuery(
    val text: String,
    val classifier: String? = null,
    val limit: Int = DEFAULT_LIMIT
) : Query {
    companion object {
        const val DEFAULT_LIMIT = 100
        const val MAX_LIMIT = 1000
        const val MAX_TEXT_LENGTH = 4096
    }

    init {
        if (text.all { it.isWhitespace() || Character.isSpaceChar(it) || it == '\u0085' }) {
            throw InvalidIartTagQueryException("iART tag text must not be blank.")
        }
        if (text.length > MAX_TEXT_LENGTH) {
            throw InvalidIartTagQueryException("iART tag text must not exceed $MAX_TEXT_LENGTH characters.")
        }
        if ('\u0000' in text) {
            throw InvalidIartTagQueryException("iART tag text must not contain NUL characters.")
        }
        if (classifier != null && classifier.all { it.isWhitespace() || Character.isSpaceChar(it) || it == '\u0085' }) {
            throw InvalidIartTagQueryException("iART classifier filter must not be blank.")
        }
        if (classifier != null && '\u0000' in classifier) {
            throw InvalidIartTagQueryException("iART classifier filter must not contain NUL characters.")
        }
        if (limit !in 1..MAX_LIMIT) {
            throw InvalidIartTagQueryException("iART tag search limit must be between 1 and $MAX_LIMIT.")
        }
    }
}
