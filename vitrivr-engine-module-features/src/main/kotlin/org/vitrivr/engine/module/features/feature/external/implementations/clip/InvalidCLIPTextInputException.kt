package org.vitrivr.engine.module.features.feature.external.implementations.clip

/**
 * A blank semantic CLIP text query is invalid input, before any remote inference.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
class InvalidCLIPTextInputException : IllegalArgumentException("CLIP text input must not be blank.")
