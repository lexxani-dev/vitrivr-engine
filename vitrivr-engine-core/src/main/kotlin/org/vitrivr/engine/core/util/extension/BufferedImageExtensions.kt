package org.vitrivr.engine.core.util.extension

import java.awt.image.BufferedImage
import java.io.ByteArrayInputStream
import java.io.IOException
import java.util.*
import javax.imageio.ImageIO

fun BufferedImage.getRGBArray(): IntArray = this.getRGB(0, 0, this.width, this.height, null, 0, this.width)

fun BufferedImage.setRGBArray(array: IntArray) = this.setRGB(0, 0, this.width, this.height, array, 0, this.width)


/**
 * Image input validation and decoding errors for retrieval queries.
 *
 * @author Vajihe Ansari
 * @version 1.0.0
 */
fun BufferedImage(dataUrl: String) : BufferedImage {
    val base64 = dataUrl.substringAfter("base64,")
    val bytes = try {
        Base64.getDecoder().decode(base64)
    } catch (e: IllegalArgumentException) {
        throw InvalidImageInputException("Invalid image input: malformed base64.", e)
    }
    val image = try {
        ImageIO.read(ByteArrayInputStream(bytes))
    } catch (e: IOException) {
        throw InvalidImageInputException("Invalid image input: image bytes cannot be decoded.", e)
    }
    return image ?: throw InvalidImageInputException("Invalid image input: empty or unsupported image bytes.")
}