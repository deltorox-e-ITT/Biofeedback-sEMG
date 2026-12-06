import javax.swing.*;
import javax.swing.border.EmptyBorder;
import java.awt.*;
import java.io.*;
import java.net.Socket;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Sistema Virtual de Rehabilitación Neuromuscular
 * Interfaz Java - Control Clínico
 */
public class ControlClinicoEMG extends JFrame {

    // ---------- Configuración de conexión ----------
    private static final String SERVER_HOST = "localhost"; // Cambiar a la IP local si corre en otra PC
    private static final int SERVER_PORT = 5050;

    // ---------- Estado de la conexión ----------
    private Socket socket;
    private BufferedReader entrada;
    private PrintWriter salida;
    private volatile boolean conectado = false;
    private Thread hiloLectura;

    // ---------- Componentes de la interfaz ----------
    private JLabel lblEstadoConexion;
    private JButton btnIniciarDetener;

    private JLabel lblVoltajeEmgValor;
    private JLabel lblUmbralValor;
    private JLabel lblAlertaValor;
    private JPanel panelAlerta;

    private JTextField txtNuevoUmbral;
    private JButton btnAplicarUmbral;

    // Patrones para extraer campos del JSON devuelto por Python
    private static final Pattern PATRON_ENVELOPE  = Pattern.compile("\"envelope\"\\s*:\\s*([-\\d.]+)");
    private static final Pattern PATRON_THRESHOLD = Pattern.compile("\"threshold\"\\s*:\\s*([-\\d.]+)");
    private static final Pattern PATRON_ALERT     = Pattern.compile("\"alert\"\\s*:\\s*(true|false)");

    public ControlClinicoEMG() {
        super("Control Clínico - Rehabilitación Neuromuscular");
        construirInterfaz();
        setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        setSize(480, 420);
        setLocationRelativeTo(null);
        setResizable(false);
    }

    private void construirInterfaz() {
        JPanel panelPrincipal = new JPanel();
        panelPrincipal.setLayout(new BoxLayout(panelPrincipal, BoxLayout.Y_AXIS));
        panelPrincipal.setBorder(new EmptyBorder(16, 16, 16, 16));
        panelPrincipal.setBackground(new Color(15, 23, 42));

        Font fontTitulo = new Font("SansSerif", Font.BOLD, 16);
        Font fontEtiqueta = new Font("SansSerif", Font.PLAIN, 12);
        Font fontValorGrande = new Font("SansSerif", Font.BOLD, 32);
        Font fontValorChico = new Font("SansSerif", Font.BOLD, 18);

        Color colorTexto = new Color(248, 250, 252);
        Color colorMuted = new Color(148, 163, 184);
        Color colorTarjeta = new Color(30, 41, 59);
        Color colorAzul = new Color(59, 130, 246);
        Color colorVerde = new Color(16, 185, 129);
        Color colorRojo = new Color(239, 68, 68);

        // --- Encabezado ---
        JLabel lblTitulo = new JLabel("SISTEMA DE REHABILITACIÓN NEUROMUSCULAR");
        lblTitulo.setFont(fontTitulo);
        lblTitulo.setForeground(colorTexto);
        lblTitulo.setAlignmentX(Component.CENTER_ALIGNMENT);
        panelPrincipal.add(lblTitulo);
        panelPrincipal.add(Box.createVerticalStrut(4));

        JLabel lblSubtitulo = new JLabel("Panel de Control Clínico");
        lblSubtitulo.setFont(fontEtiqueta);
        lblSubtitulo.setForeground(colorMuted);
        lblSubtitulo.setAlignmentX(Component.CENTER_ALIGNMENT);
        panelPrincipal.add(lblSubtitulo);
        panelPrincipal.add(Box.createVerticalStrut(14));

        // --- Estado de conexión + botón Iniciar/Detener ---
        JPanel panelConexion = new JPanel(new BorderLayout(10, 0));
        panelConexion.setBackground(colorTarjeta);
        panelConexion.setBorder(new EmptyBorder(10, 14, 10, 14));
        panelConexion.setMaximumSize(new Dimension(Integer.MAX_VALUE, 50));

        lblEstadoConexion = new JLabel("● Desconectado");
        lblEstadoConexion.setFont(fontEtiqueta.deriveFont(Font.BOLD));
        lblEstadoConexion.setForeground(colorRojo);
        panelConexion.add(lblEstadoConexion, BorderLayout.WEST);

        btnIniciarDetener = new JButton("Iniciar Sesión");
        btnIniciarDetener.addActionListener(e -> alternarConexion());
        panelConexion.add(btnIniciarDetener, BorderLayout.EAST);

        panelPrincipal.add(panelConexion);
        panelPrincipal.add(Box.createVerticalStrut(14));

        // --- Voltaje EMG ---
        JPanel panelVoltaje = crearTarjeta(colorTarjeta);
        JLabel lblEtiquetaVoltaje = new JLabel("VOLTAJE EMG (mV)");
        lblEtiquetaVoltaje.setFont(fontEtiqueta.deriveFont(Font.BOLD));
        lblEtiquetaVoltaje.setForeground(colorMuted);
        lblEtiquetaVoltaje.setAlignmentX(Component.CENTER_ALIGNMENT);

        lblVoltajeEmgValor = new JLabel("0.0");
        lblVoltajeEmgValor.setFont(fontValorGrande);
        lblVoltajeEmgValor.setForeground(colorTexto);
        lblVoltajeEmgValor.setAlignmentX(Component.CENTER_ALIGNMENT);

        panelVoltaje.add(lblEtiquetaVoltaje);
        panelVoltaje.add(lblVoltajeEmgValor);
        panelPrincipal.add(panelVoltaje);
        panelPrincipal.add(Box.createVerticalStrut(10));

        // --- Umbral actual + Alerta ---
        JPanel panelFila = new JPanel(new GridLayout(1, 2, 10, 0));
        panelFila.setBackground(new Color(15, 23, 42));
        panelFila.setMaximumSize(new Dimension(Integer.MAX_VALUE, 90));

        JPanel panelUmbral = crearTarjeta(colorTarjeta);
        JLabel lblEtiquetaUmbral = new JLabel("UMBRAL ACTUAL");
        lblEtiquetaUmbral.setFont(fontEtiqueta.deriveFont(Font.BOLD));
        lblEtiquetaUmbral.setForeground(colorMuted);
        lblEtiquetaUmbral.setAlignmentX(Component.CENTER_ALIGNMENT);
        lblUmbralValor = new JLabel("0.0");
        lblUmbralValor.setFont(fontValorChico);
        lblUmbralValor.setForeground(colorAzul);
        lblUmbralValor.setAlignmentX(Component.CENTER_ALIGNMENT);
        panelUmbral.add(lblEtiquetaUmbral);
        panelUmbral.add(lblUmbralValor);

        panelAlerta = crearTarjeta(colorTarjeta);
        JLabel lblEtiquetaAlerta = new JLabel("ESTADO");
        lblEtiquetaAlerta.setFont(fontEtiqueta.deriveFont(Font.BOLD));
        lblEtiquetaAlerta.setForeground(colorMuted);
        lblEtiquetaAlerta.setAlignmentX(Component.CENTER_ALIGNMENT);
        lblAlertaValor = new JLabel("Normal");
        lblAlertaValor.setFont(fontValorChico);
        lblAlertaValor.setForeground(colorVerde);
        lblAlertaValor.setAlignmentX(Component.CENTER_ALIGNMENT);
        panelAlerta.add(lblEtiquetaAlerta);
        panelAlerta.add(lblAlertaValor);

        panelFila.add(panelUmbral);
        panelFila.add(panelAlerta);
        panelPrincipal.add(panelFila);
        panelPrincipal.add(Box.createVerticalStrut(14));

        // --- Control: Ajustar Umbral ---
        JPanel panelControl = crearTarjeta(colorTarjeta);
        JLabel lblEtiquetaControl = new JLabel("AJUSTAR UMBRAL DE FATIGA (mV/ADC)");
        lblEtiquetaControl.setFont(fontEtiqueta.deriveFont(Font.BOLD));
        lblEtiquetaControl.setForeground(colorMuted);
        lblEtiquetaControl.setAlignmentX(Component.CENTER_ALIGNMENT);
        panelControl.add(lblEtiquetaControl);
        panelControl.add(Box.createVerticalStrut(8));

        JPanel panelEntradaUmbral = new JPanel(new FlowLayout(FlowLayout.CENTER, 8, 0));
        panelEntradaUmbral.setBackground(colorTarjeta);
        txtNuevoUmbral = new JTextField("600", 8);
        btnAplicarUmbral = new JButton("Aplicar");
        btnAplicarUmbral.addActionListener(e -> aplicarNuevoUmbral());
        panelEntradaUmbral.add(txtNuevoUmbral);
        panelEntradaUmbral.add(btnAplicarUmbral);
        panelControl.add(panelEntradaUmbral);

        panelPrincipal.add(panelControl);
        setContentPane(panelPrincipal);

        establecerControlesHabilitados(false);
    }

    private JPanel crearTarjeta(Color fondo) {
        JPanel panel = new JPanel();
        panel.setLayout(new BoxLayout(panel, BoxLayout.Y_AXIS));
        panel.setBackground(fondo);
        panel.setBorder(new EmptyBorder(12, 12, 12, 12));
        return panel;
    }

    private void establecerControlesHabilitados(boolean habilitado) {
        txtNuevoUmbral.setEnabled(habilitado);
        btnAplicarUmbral.setEnabled(habilitado);
    }

    private void alternarConexion() {
        if (!conectado) {
            iniciarConexion();
        } else {
            detenerConexion();
        }
    }

    private void iniciarConexion() {
        btnIniciarDetener.setEnabled(false);
        new Thread(() -> {
            try {
                socket = new Socket(SERVER_HOST, SERVER_PORT);
                entrada = new BufferedReader(new InputStreamReader(socket.getInputStream()));
                salida = new PrintWriter(socket.getOutputStream(), true);
                conectado = true;

                SwingUtilities.invokeLater(() -> {
                    lblEstadoConexion.setText("● Conectado");
                    lblEstadoConexion.setForeground(new Color(16, 185, 129));
                    btnIniciarDetener.setText("Detener Sesión");
                    btnIniciarDetener.setEnabled(true);
                    establecerControlesHabilitados(true);
                });

                hiloLectura = new Thread(this::escucharServidor);
                hiloLectura.setDaemon(true);
                hiloLectura.start();

            } catch (IOException ex) {
                SwingUtilities.invokeLater(() -> {
                    JOptionPane.showMessageDialog(this,
                            "No se pudo conectar al servidor en " + SERVER_HOST + ":" + SERVER_PORT
                                    + "\n¿Está corriendo rehab_server.py?",
                            "Error de conexión", JOptionPane.ERROR_MESSAGE);
                    btnIniciarDetener.setEnabled(true);
                });
            }
        }).start();
    }

    private void detenerConexion() {
        conectado = false;
        try {
            if (socket != null) socket.close();
        } catch (IOException ignored) {}
        lblEstadoConexion.setText("● Desconectado");
        lblEstadoConexion.setForeground(new Color(239, 68, 68));
        btnIniciarDetener.setText("Iniciar Sesión");
        establecerControlesHabilitados(false);
    }

    private void escucharServidor() {
        try {
            String linea;
            while (conectado && (linea = entrada.readLine()) != null) {
                final String lineaFinal = linea;
                SwingUtilities.invokeLater(() -> actualizarConDatos(lineaFinal));
            }
        } catch (IOException ignored) {
        } finally {
            if (conectado) {
                SwingUtilities.invokeLater(this::detenerConexion);
            }
        }
    }

    private void actualizarConDatos(String jsonLinea) {
        Double envelope = extraerNumero(PATRON_ENVELOPE, jsonLinea);
        Double threshold = extraerNumero(PATRON_THRESHOLD, jsonLinea);
        Boolean alerta = extraerBooleano(PATRON_ALERT, jsonLinea);

        if (envelope != null) {
            lblVoltajeEmgValor.setText(String.format("%.1f", envelope));
        }
        if (threshold != null) {
            lblUmbralValor.setText(String.format("%.1f", threshold));
        }
        if (alerta != null) {
            if (alerta) {
                lblAlertaValor.setText("FATIGA");
                lblAlertaValor.setForeground(new Color(239, 68, 68));
                panelAlerta.setBackground(new Color(127, 29, 29));
            } else {
                lblAlertaValor.setText("Normal");
                lblAlertaValor.setForeground(new Color(16, 185, 129));
                panelAlerta.setBackground(new Color(30, 41, 59));
            }
        }
    }

    private Double extraerNumero(Pattern patron, String texto) {
        Matcher m = patron.matcher(texto);
        if (m.find()) {
            try {
                return Double.parseDouble(m.group(1));
            } catch (NumberFormatException ex) {
                return null;
            }
        }
        return null;
    }

    private Boolean extraerBooleano(Pattern patron, String texto) {
        Matcher m = patron.matcher(texto);
        if (m.find()) {
            return Boolean.parseBoolean(m.group(1));
        }
        return null;
    }

    private void aplicarNuevoUmbral() {
        if (!conectado || salida == null) return;
        String texto = txtNuevoUmbral.getText().trim();
        try {
            double valor = Double.parseDouble(texto);
            
            // Envío con salto de línea explícito e inmediato
            salida.print("SET_THRESHOLD:" + valor + "\n");
            salida.flush();
            
        } catch (NumberFormatException ex) {
            JOptionPane.showMessageDialog(this, "Escribe un número válido para el umbral.",
                    "Valor inválido", JOptionPane.WARNING_MESSAGE);
        }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> {
            ControlClinicoEMG ventana = new ControlClinicoEMG();
            ventana.setVisible(true);
        });
    }
}