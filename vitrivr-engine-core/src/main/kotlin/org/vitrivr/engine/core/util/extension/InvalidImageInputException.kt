package org.vitrivr.engine.core.util.extension

/**
 * Encoded query image bytes cannot be decoded; distinct from downstream retrieval failures.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class InvalidImageInputException(message: String, cause: Throwable? = null) : IllegalArgumentException(message, cause)
