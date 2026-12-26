import CytoscapeComponent from "react-cytoscapejs";
import { Network } from "lucide-react";

function buildIpdrElements(records) {
  const nodes = new Map();
  const edges = [];

  records.forEach((record, index) => {
    const subscriber = String(record.subscriber_number);
    const ip = String(record.ip_address);
    const sessionId = `session-${index}`;

    const subscriberId = `subscriber-${subscriber}`;
    const ipId = `ip-${ip}`;

    if (!nodes.has(subscriberId)) {
      nodes.set(subscriberId, {
        data: {
          id: subscriberId,
          label: `Subscriber\n${subscriber}`,
          kind: "subscriber"
        }
      });
    }

    if (!nodes.has(ipId)) {
      nodes.set(ipId, {
        data: {
          id: ipId,
          label: `IP Address\n${ip}`,
          kind: "ip"
        }
      });
    }

    nodes.set(sessionId, {
      data: {
        id: sessionId,
        label: `Session ${index + 1}\n${record.data_volume_mb} MB`,
        kind: "session"
      }
    });

    edges.push({
      data: {
        id: `subscriber-edge-${index}`,
        source: subscriberId,
        target: ipId,
        label: "IP association"
      }
    });

    edges.push({
      data: {
        id: `session-edge-${index}`,
        source: ipId,
        target: sessionId,
        label: "Session",
        sourceFile: record.source_file,
        sourceRow: record.source_row
      }
    });
  });

  return [...nodes.values(), ...edges];
}

const ipdrStylesheet = [
  {
    selector: "node",
    style: {
      label: "data(label)",
      color: "#ffffff",
      "font-size": 11,
      "font-weight": 600,
      "text-valign": "center",
      "text-halign": "center",
      "text-wrap": "wrap",
      "text-max-width": 115,
      width: 105,
      height: 65,
      "background-color": "#315f9e",
      "border-width": 2,
      "border-color": "#8db9f5"
    }
  },
  {
    selector: 'node[kind = "ip"]',
    style: {
      "background-color": "#147d75",
      "border-color": "#69d4c2"
    }
  },
  {
    selector: 'node[kind = "session"]',
    style: {
      "background-color": "#8055a8",
      "border-color": "#c4a0ed",
      width: 115,
      height: 75
    }
  },
  {
    selector: "edge",
    style: {
      width: 2,
      "line-color": "#7795bd",
      "target-arrow-color": "#7795bd",
      "target-arrow-shape": "triangle",
      "curve-style": "bezier",
      label: "data(label)",
      color: "#b8c8dd",
      "font-size": 9,
      "text-background-color": "#172438",
      "text-background-opacity": 0.9,
      "text-background-padding": 3
    }
  },
  {
    selector: "node:selected",
    style: {
      "border-width": 4,
      "border-color": "#72e0c4"
    }
  }
];

function IpdrNetwork({ records = [] }) {
  const validRecords = Array.isArray(records)
    ? records.filter(record =>
        record.subscriber_number &&
        record.ip_address
      )
    : [];

  if (!validRecords.length) {
    return (
      <div className="network-empty">
        <Network size={30} />
        <h3>No IPDR sessions available</h3>
        <p>Import IPDR records with matching subscriber details.</p>
      </div>
    );
  }

  const elements = buildIpdrElements(validRecords);

  return (
    <div>
      <div className="network-visual">
        <CytoscapeComponent
          elements={elements}
          stylesheet={ipdrStylesheet}
          layout={{
            name: "cose",
            animate: false,
            nodeRepulsion: 8000,
            idealEdgeLength: 130,
            gravity: 0.3,
            padding: 35
          }}
          style={{
            width: "100%",
            height: "460px"
          }}
          cy={cy => {
            cy.off("tap", "node");
            cy.on("tap", "node", event => {
              console.info(
                "Selected IPDR network node:",
                event.target.data()
              );
            });
          }}
        />
      </div>

      <h3 className="subsection-title">IPDR session details</h3>

      <div className="record-list">
        {validRecords.map((record, index) => (
          <div className="record-item" key={index}>
            <div className="record-field">
              <span>Subscriber number</span>
              <strong>{record.subscriber_number}</strong>
            </div>

            <div className="record-field">
              <span>IP address</span>
              <strong>{record.ip_address}</strong>
            </div>

            <div className="record-field">
              <span>Session start</span>
              <strong>{record.session_start}</strong>
            </div>

            <div className="record-field">
              <span>Session end</span>
              <strong>{record.session_end}</strong>
            </div>

            <div className="record-field">
              <span>Data volume</span>
              <strong>{record.data_volume_mb} MB</strong>
            </div>

            <div className="record-field">
              <span>Source evidence</span>
              <strong>
                {record.source_file || "Unknown"}
                {" · Row "}
                {record.source_row ?? "Unknown"}
              </strong>
            </div>
          </div>
        ))}
      </div>

      <p className="network-disclaimer">
        IPDR associations show recorded subscriber-to-IP session
        relationships. They do not independently identify the person
        operating a device or prove wrongdoing.
      </p>
    </div>
  );
}

export default IpdrNetwork;
