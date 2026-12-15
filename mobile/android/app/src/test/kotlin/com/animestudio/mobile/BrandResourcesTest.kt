package com.animestudio.mobile

import org.junit.Assert.*
import org.junit.Test
import java.io.File

class BrandResourcesTest {
    @Test fun adaptiveAndLaunchArtworkUseCanonicalLogoImagesAndCanvas() {
        val root=File(requireNotNull(System.getProperty("androidRoot")))
        val generated=root.resolve("app/build/generated/brandResources")
        val canonical=root.resolve("../../docs/logo.png").readBytes()
        val logo=generated.resolve("drawable-nodpi/vs_logo.png")
        assertTrue(logo.isFile)
        assertTrue(canonical.contentEquals(logo.readBytes()))
        assertTrue(generated.resolve("drawable-nodpi/vs_launcher_foreground.png").isFile)
        assertTrue(generated.resolve("drawable-nodpi/vs_launcher_monochrome.png").isFile)
        assertTrue(generated.resolve("drawable/vs_launcher_background.xml").isFile)
        val adaptive=generated.resolve("mipmap-anydpi/ic_launcher.xml").readText()
        assertTrue(adaptive.contains("<monochrome"))
        assertTrue(adaptive.contains("@drawable/vs_launcher_foreground"))
        assertTrue(adaptive.contains("@drawable/vs_launcher_monochrome"))
        assertTrue(adaptive.contains("@drawable/vs_launcher_background"))
        val colors=generated.resolve("values/brand_colors.xml").readText()
        val tokens=root.resolve("../contract/tokens.json").readText()
        val rgba=Regex("\\\"dark\\\"\\s*:\\s*\\{\\s*\\\"canvas\\\"\\s*:\\s*\\\"(#[a-fA-F0-9]{8})").find(tokens)!!.groupValues[1]
        assertTrue(colors.contains("#"+rgba.substring(7)+rgba.substring(1,7)))
        assertTrue(root.resolve("app/src/main/AndroidManifest.xml").readText().contains("@mipmap/ic_launcher"))
        assertTrue(root.resolve("app/src/main/res/values-v31/styles.xml").readText().contains("@mipmap/ic_launcher"))
    }
}
