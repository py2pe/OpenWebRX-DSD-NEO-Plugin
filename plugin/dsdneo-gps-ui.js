/* SPDX-License-Identifier: GPL-3.0-or-later
 * Shared, bounded diagnostic text; no raw data, identities or coordinates. */
(function(){
    "use strict";
    var labels = {
        displayed:"Posição disponível",valid_hidden:"Posição válida sem exibição",
        slot_unknown:"Slot não confirmado",frequency_mismatch:"Frequência divergente",
        identity_unverified:"Identidade não confirmada",weak_check:"Verificação insuficiente",
        stale_fix:"Fix possivelmente antigo",not_live:"Relatório não recebido ao vivo",
        invalid:"Relatório incompleto, inválido ou expirado",
        unsupported:"Formato não associado",other_family:"Outra família",
        rx_expired:"Recepção expirada",fix_expired:"Fix fora da janela",
        protocol_mismatch:"Protocolo divergente",phase_mismatch:"Fase P25 divergente",
        scope_mismatch:"Sistema divergente",sequence_gap:"Lacuna na telemetria GPS",
        duplicate_report:"Relatório repetido/fora de ordem"
    };
    var formats=["LRRP","LOCN","Embedded GPS","USBD LIP","Motorola APX","L3Harris","NXDN GPS","DPRS","LIP"];
    window.NeoGpsBaseline = function(diag) {
        var b=Object.assign({},diag&&diag.counts);
        b._formats=Object.assign({},diag&&diag.formats);
        return b;
    };
    window.NeoGpsDiagnostics = function(diag, baseline) {
        if (!diag || !diag.counts) return "Nenhum relatório de posição recebido nesta sessão";
        var counts = [], total = 0;
        Object.keys(labels).forEach(function(k) {
            var n = diag.counts[k];
            var prior=baseline && baseline[k];
            if (Number.isInteger(prior) && n>=prior) n-=prior;
            if (Number.isInteger(n) && n>0 && n<=1000000) {
                if(k!=="sequence_gap")total+=n; counts.push(labels[k]+": "+n);
            }
        });
        if (!counts.length) return "Nenhum relatório de posição recebido nesta sessão";
        var received=[];
        formats.forEach(function(k){
            var n=diag.formats&&diag.formats[k], prior=baseline&&baseline._formats&&baseline._formats[k];
            if(Number.isInteger(prior)&&n>=prior)n-=prior;
            if(Number.isInteger(n)&&n>0&&n<=1000000)received.push(k+": "+n);
        });
        return "Relatórios GPS: "+total+"\n"+counts.join(" · ")+(received.length?"\nFormatos válidos: "+received.join(" · "):"")+
            (labels[diag.last] && counts.some(function(x){return x.indexOf(labels[diag.last]+": ")===0;}) ? "\nÚltimo: "+labels[diag.last] : "");
    };
}());
