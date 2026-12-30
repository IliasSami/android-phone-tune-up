import com.android.apksig.ApkSigner;
import com.android.apksig.ApkVerifier;
import java.io.File;
import java.io.FileInputStream;
import java.nio.file.Files;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;
import java.util.List;

/** Sign.java in.apk out.apk keystore passwordFile : signs, then checks the signature. */
public class Sign {
    public static void main(String[] a) throws Exception {
        char[] pass = Files.readString(new File(a[3]).toPath()).trim().toCharArray();
        KeyStore ks = KeyStore.getInstance("PKCS12");
        try (var in = new FileInputStream(a[2])) { ks.load(in, pass); }
        var signer = new ApkSigner.SignerConfig.Builder("widgets", (PrivateKey) ks.getKey("widgets", pass), List.of((X509Certificate) ks.getCertificate("widgets"))).build();
        new ApkSigner.Builder(List.of(signer)).setInputApk(new File(a[0])).setOutputApk(new File(a[1])).setMinSdkVersion(31).setAlignmentPreserved(false).build().sign();
        var r = new ApkVerifier.Builder(new File(a[1])).build().verify();
        System.out.println("signature valid: " + r.isVerified() + " " + r.getErrors());
        if (!r.isVerified()) System.exit(1);
    }
}
