package org.vitrivr.engine.core.model.query.fulltext

/**
 * Invalid user input for native search over persisted original iART labels.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class InvalidIartTagQueryException(message: String) : IllegalArgumentException(message)
