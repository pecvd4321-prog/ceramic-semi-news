# Keep kotlinx.serialization models
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class com.ceramicsemi.news.data.**$$serializer { *; }
-keepclassmembers class com.ceramicsemi.news.data.** {
    *** Companion;
}
-keepclasseswithmembers class com.ceramicsemi.news.data.** {
    kotlinx.serialization.KSerializer serializer(...);
}
