/* Generate just the Android lifecycle declarations for our ARM implementation.
 * Uses open-source libraries already bundled with the lab's Ghidra.
 * No app, firmware, vendor classes, SDK platform or system key is an input. */
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.Base64;
import java.util.Date;
import java.math.BigInteger;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.bouncycastle.asn1.x500.X500Name;
import org.bouncycastle.cert.jcajce.JcaX509v3CertificateBuilder;
import org.bouncycastle.cms.CMSProcessableByteArray;
import org.bouncycastle.cms.CMSSignedDataGenerator;
import org.bouncycastle.cms.jcajce.JcaSignerInfoGeneratorBuilder;
import org.bouncycastle.operator.jcajce.JcaContentSignerBuilder;
import org.bouncycastle.operator.jcajce.JcaDigestCalculatorProviderBuilder;
import org.jf.dexlib2.DexFileFactory;
import org.jf.dexlib2.Opcodes;
import org.jf.dexlib2.immutable.*;
import org.jf.dexlib2.immutable.instruction.*;
import org.jf.dexlib2.immutable.reference.*;
import static org.jf.dexlib2.Opcode.*;

class Bridge {
    private static final int PUBLIC = 1, STATIC = 8, NATIVE = 256, CONSTRUCTOR = 65536;
    // Declare object types by their Java names throughout the bridge.
    private static String type(String javaName) {
        return "L" + javaName.replace('.', '/') + ";";
    }

    private static final String CONTEXT = type("android.content.Context");
    private static final String INTENT = type("android.content.Intent");
    private static final String PARCEL = type("android.os.Parcel");
    private final String name, parent;
    private final List<ImmutableMethod> methods = new ArrayList<>();

    Bridge(String name, String parent) {
        this.name = type(name);
        this.parent = type(parent);
        List<String> args = parent.equals("android.view.View") ? List.of(CONTEXT) : List.of();
        int count = 1 + args.size();
        // Constructor just forwards this and, for a View, the Context.
        var base = new ImmutableMethodReference(this.parent, "<init>", args, "V");
        var body = new ImmutableMethodImplementation(count, List.of(
            new ImmutableInstruction3rc(INVOKE_DIRECT_RANGE, 0, count, base),
            new ImmutableInstruction10x(RETURN_VOID)), List.of(), List.of());
        add("<init>", "V", args, PUBLIC | CONSTRUCTOR, body);
    }

    private void add(String method, String result, List<String> args, int flags,
                     ImmutableMethodImplementation body) {
        var params = args.stream().map(t -> new ImmutableMethodParameter(t, Set.of(), null)).toList();
        methods.add(new ImmutableMethod(name, method, params, result, flags, Set.of(), Set.of(), body));
    }

    Bridge load() {
        // The library lives only in the temporary QEMU boot archive.
        var load = new ImmutableMethodReference(type("java.lang.System"), "load",
                                               List.of(type("java.lang.String")), "V");
        var body = new ImmutableMethodImplementation(1, List.of(
            new ImmutableInstruction21c(CONST_STRING, 0, new ImmutableStringReference("/birch.so")),
            new ImmutableInstruction3rc(INVOKE_STATIC_RANGE, 0, 1, load),
            new ImmutableInstruction10x(RETURN_VOID)), List.of(), List.of());
        add("<clinit>", "V", List.of(), STATIC | CONSTRUCTOR, body);
        return this;
    }

    Bridge callback(String method, String result, String... args) {
        add(method, result, List.of(args), PUBLIC | NATIVE, null);
        return this;
    }

    ImmutableClassDef build(String... interfaces) {
        return new ImmutableClassDef(name, PUBLIC, parent, List.of(interfaces), null, Set.of(), List.of(), methods);
    }

    private static String digest(byte[] data) throws Exception {
        return Base64.getEncoder().encodeToString(MessageDigest.getInstance("SHA-1").digest(data));
    }

    private static void entry(ZipOutputStream jar, String name, byte[] data) throws Exception {
        jar.putNextEntry(new ZipEntry(name));
        jar.write(data);
        jar.closeEntry();
    }

    // Only our two fresh declarations. API 10 requires a v1 JAR signature
    // directly over the signature file. No persistent identity or keystore.
    private static void packageHome(byte[] dex, byte[] xml) throws Exception {
        var rsa = KeyPairGenerator.getInstance("RSA");
        rsa.initialize(2048);
        var identity = rsa.generateKeyPair();
        var name = new X500Name("CN=Virtual Home");
        var cert = new JcaX509v3CertificateBuilder(name, BigInteger.ONE, new Date(),
            new Date(System.currentTimeMillis() + 86400000L * 365), name, identity.getPublic())
            .build(new JcaContentSignerBuilder("SHA256withRSA").build(identity.getPrivate()));
        String mf = "Manifest-Version: 1.0\r\n\r\n";
        String sections = "";
        try (var apk = new ZipOutputStream(Files.newOutputStream(Path.of("Birch.apk")))) {
            for (String file : List.of("AndroidManifest.xml", "classes.dex")) {
                byte[] data = file.equals("classes.dex") ? dex : xml;
                entry(apk, file, data);
                String label = "Name: " + file + "\r\nSHA1-Digest: ";
                String section = label + digest(data) + "\r\n\r\n";
                mf += section;
                sections += label + digest(section.getBytes()) + "\r\n\r\n";
            }
            byte[] sf = ("Signature-Version: 1.0\r\nSHA1-Digest-Manifest: " +
                         digest(mf.getBytes()) + "\r\n\r\n" + sections).getBytes();
            var cms = new CMSSignedDataGenerator();
            cms.addCertificate(cert);
            cms.addSignerInfoGenerator(new JcaSignerInfoGeneratorBuilder(
                new JcaDigestCalculatorProviderBuilder().build()).setDirectSignature(true)
                .build(new JcaContentSignerBuilder("SHA1withRSA").build(identity.getPrivate()), cert));
            var signature = cms.generate(new CMSProcessableByteArray(sf), false);
            entry(apk, "META-INF/MANIFEST.MF", mf.getBytes());
            entry(apk, "META-INF/HOME.SF", sf);
            entry(apk, "META-INF/HOME.RSA", signature.toASN1Structure().getEncoded("DER"));
        }
    }

    public static void main(String[] args) throws Exception {
        var classes = List.of(
            new Bridge("com.android.launcher2.Launcher", "android.app.Activity").load()
                .callback("onCreate", "V", type("android.os.Bundle"))
                .callback("onNewIntent", "V", INTENT).callback("onBackPressed", "V")
                .callback("onResume", "V").callback("onPause", "V")
                .callback("onWindowFocusChanged", "V", "Z")
                .callback("onDestroy", "V").build(),
            new Bridge("com.android.launcher2.service.MyService", "android.app.Service").load()
                .callback("onBind", type("android.os.IBinder"), INTENT).build(),
            new Bridge("lab.Preview", "android.os.Binder")
                .callback("onTransact", "Z", "I", PARCEL, PARCEL, "I").build(),
            new Bridge("lab.Events", "android.content.BroadcastReceiver")
                .callback("onReceive", "V", CONTEXT, INTENT).build(),
            new Bridge("lab.Cabin", "com.hkmc.hvac.HVACListener")
                .callback("onDatcStatus", "V", type("com.hkmc.hvac.DatcStatus")).build(),
            new Bridge("lab.Light", "com.hkmc.setup.VideoSetupListener")
                .callback("onDimChanged", "V", "I")
                .callback("onIlluminateStatusChanged", "V", "Z").build(),
            new Bridge("lab.Warm", "java.lang.Thread")
                .callback("run", "V").build(),
            new Bridge("lab.Connected", "java.lang.Object")
                .callback("run", "V").build(type("java.lang.Runnable")),
            new Bridge("lab.Timeout", "java.lang.Object")
                .callback("run", "V").build(type("java.lang.Runnable")),
            new Bridge("lab.Panel", "android.view.View")
                .callback("run", "V")
                .callback("applyKey", "V", "I")
                .callback("onDraw", "V", type("android.graphics.Canvas"))
                .callback("onTouchEvent", "Z", type("android.view.MotionEvent")).build(type("java.lang.Runnable")));
        DexFileFactory.writeDexFile("classes.dex", new ImmutableDexFile(Opcodes.forApi(10), classes));
        packageHome(Files.readAllBytes(Path.of("classes.dex")), Files.readAllBytes(Path.of("AndroidManifest.xml")));
    }
}
