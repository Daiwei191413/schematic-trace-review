# Capture 16.6. Use the driver on a short-lived copy only.
fconfigure stdout -encoding utf-8 -translation lf -buffering line
load [lindex $argv 1] DboTclWriteBasic
proc cs s {DboTclHelper_sMakeCString $s}
proc get {o method} {set v [cs {}];$o $method $v;return [DboTclHelper_sGetConstCharPtr $v]}
proc prop {o key} {set v [cs {}];$o GetEffectivePropStringValue [cs $key] $v;return [DboTclHelper_sGetConstCharPtr $v]}
proc point p {return [list [DboTclHelper_sGetCPointX $p] [DboTclHelper_sGetCPointY $p]]}
proc required {obj label} {if {$obj eq "NULL" || $obj eq ""} {error "Cannot read $label"};return $obj}
proc row args {
 set a {}
 foreach v $args {lappend a [string map [list "%" "%25" "\t" "%09" "\r" "%0D" "\n" "%0A"] $v]}
 puts [join $a "\t"]
}
set st [DboState]
set ses [DboTclHelper_sCreateSession]
set design [required [$ses GetDesignAndSchematics [cs [lindex $argv 0]] $st] design]
if {[$st Failed]} {error "Open failed"}
set root [required [$design GetRootOccurrence $st] root]
set sch [required [$design GetRootSchematic $st] schematic]
set si [$design NewSchematicOccurrencesIter $st]
set count 0
for {set x [$si NextSchematicOccurrence $st]} {$x ne "NULL"} {set x [$si NextSchematicOccurrence $st]} {incr count}
delete_DboDesignSchematicOccurrencesIter $si
set expected [$sch GetPageCount $st]
row ROOT [get $sch GetName] $count $expected
set ni [$sch NewPageNamesIter $st]
for {set i 0} {$i<$expected} {incr i} {row NAME [$ni NextName $st]}
delete_DboSchematicPageNamesIter $ni
set pages [$sch NewPagesIter $st]
set seen 0
set physical 0
for {set p [$pages NextPage $st]} {$p ne "NULL"} {set p [$pages NextPage $st]} {
 incr seen
 set pg [get $p GetName]
 row PAGE $pg [$p GetPartInstCount $st] [$p GetOffPageConnectorCount $st] [$p GetWireCount $st] [$p GetBusEntryCount $st] [$p GetPortCount $st]
 set parts [$p NewPartInstsIter $st]
 for {set o [$parts NextPartInst $st]} {$o ne "NULL"} {set o [$parts NextPartInst $st]} {
  set ref [get $o GetReference]
  set v [list PART $pg $ref [get $o GetPartValue]]
  foreach k {{PCB Footprint} Description {Part Number} MPN DNI {Source Part} Manufacturer Assembly DNP} {lappend v [prop $o $k]}
  eval row $v
  set pins [$o NewPinsIter $st]
  for {set a [$pins NextPin $st]} {$a ne "NULL"} {set a [$pins NextPin $st]} {
   set net [$a GetNet $st];set name {}
   if {$net ne "NULL"} {set name [get $net GetNetName]}
   incr physical
   row PIN $pg $ref [get $a GetPinNumber] [get $a GetPinName] $name [$a GetIsNoConnect $st] [point [$a GetOffsetHotSpot $st]]
  }
  delete_DboPartInstPinsIter $pins
 }
 delete_DboPagePartInstsIter $parts
 set ports [$p NewOffPageConnectorsIter $st $::IterDefs_ALL]
 for {set a [$ports NextOffPageConnector $st]} {$a ne "NULL"} {set a [$ports NextOffPageConnector $st]} {
  set n [$a GetNet $st];set name {}
  if {$n ne "NULL"} {set name [get $n GetNetName]}
  row PORT $pg [get $a GetName] $name [point [$a GetOffsetHotSpot $st]]
 }
 delete_DboPageOffPageConnectorsIter $ports
 set gg [$p NewCommentGraphicsIter $st]
 for {set x [$gg NextCommentGraphic $st]} {$x ne "NULL"} {set x [$gg NextCommentGraphic $st]} {
  set text [DboGraphicInstanceToDboGraphicCommentTextInst $x]
  if {$text ne "NULL"} {
   row NOTE $pg [DboGraphicCommentTextInst_sGetLocationX $text $st] [DboGraphicCommentTextInst_sGetLocationY $text $st] [get [$text GetDboCommentText] GetText]
  }
 }
 delete_DboPageCommentGraphicsIter $gg
 row CLOSE $pg
}
delete_DboSchematicPagesIter $pages
set nets [$design NewFlatNetsIter $st];set idx 0
for {set f [$nets NextFlatNet $st]} {$f ne "NULL"} {set f [$nets NextFlatNet $st]} {
 incr idx
 row NET $idx [get $f GetName]
 set members [$f NewPortOccurrencesIter $st]
 for {set m [$members NextPortOccurrence $st]} {$m ne "NULL"} {set m [$members NextPortOccurrence $st]} {
  set a [$m GetPortInst $st]
  if {$a eq "NULL" || $a eq ""} {
   set flag unknown
   if {![catch {$m IsOrphanPort $st} f1] || ![catch {$m IsOrphanPort} f1]} {set flag $f1}
   row UNRESOLVED $idx $flag
   continue
  }
  set parent [required [DboOccurrenceToDboInstOccurrence [DboBaseObjectToDboOccurrence [$m GetParent]]] instance]
  row MEMBER $idx [get $parent GetReference] [get $a GetPinNumber]
 }
 delete_DboFlatNetPortOccurrencesIter $members
}
delete_DboDesignFlatNetsIter $nets
delete_DboSession $ses
row END $seen $physical $idx

